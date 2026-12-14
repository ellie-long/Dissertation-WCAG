#!/usr/bin/env python3
"""
pdf_text_audit.py — audit a PDF's text layer the way assistive technology sees it.

Why this exists
---------------
Twice during the review of one document, careful readers
concluded that `pdftotext` was "dropping Greek glyphs" and "rendering \\neq as =".
Both conclusions were wrong, and wrong in the same way: the characters were present
in the text layer, but the *terminal* displaying them was lossy — a UTF-8 stream read
through a cp1252 console shows lambda as "Î»", and a combining overlay renders on top
of the preceding character (or nowhere), so U+0338 + "=" looks exactly like "=".

The lesson is not "use a different extractor". Four extractors were compared on that
document — pdftotext -layout, -raw, default, and pypdf — and all four returned an
*identical* non-ASCII glyph inventory. The lesson is:

    Never judge a PDF's text layer by looking at extracted text in a terminal.
    Compare it by codepoint, programmatically.

What this checks
----------------
Real defects that are invisible to the eye but break assistive technology:

  PUA    Private Use Area codepoints (U+E000-U+F8FF). These carry no Unicode
         meaning at all. In TeX output they are usually Computer Modern extensible
         delimiter pieces — the segments of a big curly brace — so a screen reader
         reaching a `cases` environment gets nothing usable.

  COMB   Combining marks that precede their base character instead of following it.
         Unicode requires base-then-mark. LaTeX's \\neq emits U+0338 (combining long
         solidus) *before* the "=", so the overlay lands on whatever came before and
         the "=" is left bare: AT reads "equals" where the document means "not equal".

  CTRL   Control or format characters that should not be in a text layer.

  REPL   U+FFFD replacement characters — a genuine extraction or encoding failure.

Use for the OTHER job
---------------------
Checking "did my edit change the rendered output?" is a *different* question and this
is the wrong tool for it. Text extraction cannot see spacing, layout or glyph
positioning. Rasterise and compare pixels instead:

    pdftoppm -r 150 -png before.pdf out/before
    pdftoppm -r 150 -png after.pdf  out/after
    # then diff the PNGs pairwise

That is ground truth for equivalence, and it is cheap.

Usage
-----
    python tools/pdf_text_audit.py FILE.pdf [FILE2.pdf ...]
    python tools/pdf_text_audit.py --inventory FILE.pdf    # list every non-ASCII glyph

Exit code is 1 if any defect class is non-empty, so it can gate a build.
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

PUA_RANGES = ((0xE000, 0xF8FF), (0xF0000, 0xFFFFD), (0x100000, 0x10FFFD))


# ---------------------------------------------------------------------------
# Extractor resolution
#
# This tool exists because the same PDF can look different through different
# lenses. That warning applies to the tool itself: `pdftotext` is a name, not a
# program. On this machine bare `pdftotext` resolves to Git for Windows'
# Xpdf 4.00 (/mingw64/bin), while `pdfinfo` resolves to poppler 24.04.0 shipped
# with MiKTeX -- two different extractors from one PATH lookup. They disagree
# about the DEFAULT OUTPUT ENCODING: poppler emits UTF-8, Xpdf emits Latin-1,
# so reading the output as UTF-8 raised UnicodeDecodeError on a byte that was
# simply '±' in another encoding. Silently swapping extractors would be worse
# than crashing: the PUA and combining-mark censuses this tool reports would
# quietly become measurements of a different thing.
#
# So: resolve poppler deliberately, pass -enc UTF-8 explicitly rather than
# trusting a default, and refuse to run on an unrecognised extractor.
# ---------------------------------------------------------------------------

POPPLER_HINTS = [
    # MiKTeX ships poppler's pdftotext under its own bin directory.
    Path(os.environ.get("LOCALAPPDATA", ""))
    / "Programs" / "MiKTeX" / "miktex" / "bin" / "x64" / "pdftotext.exe",
]


def resolve_pdftotext():
    """Return a path to poppler's pdftotext, or exit with an explanation."""
    candidates = []
    for hint in POPPLER_HINTS:
        if hint.is_file():
            candidates.append(str(hint))
    found = shutil.which("pdftotext")
    if found:
        candidates.append(found)

    checked = []
    for cand in candidates:
        try:
            banner = subprocess.run(
                [cand, "-v"], capture_output=True, text=True, timeout=30
            )
        except (OSError, subprocess.SubprocessError):
            continue
        blurb = (banner.stdout or "") + (banner.stderr or "")
        if "poppler" in blurb.lower():
            return cand
        checked.append((cand, blurb.strip().splitlines()[0] if blurb.strip() else "?"))

    sys.stderr.write(
        "pdf_text_audit: could not find poppler's pdftotext.\n\n"
        "This tool reports exact codepoint censuses, so the extractor must be\n"
        "pinned -- a different pdftotext measures a different thing. Candidates\n"
        "checked:\n"
    )
    for cand, blurb in checked:
        sys.stderr.write(f"  {cand}\n      -> {blurb}\n")
    if not checked:
        sys.stderr.write("  (none found on PATH or at the known MiKTeX location)\n")
    sys.stderr.write(
        "\nInstall poppler-utils, or put MiKTeX's bin directory ahead of\n"
        "Git for Windows' /mingw64/bin on PATH.\n"
    )
    sys.exit(2)


PDFTOTEXT = None  # resolved once, in main()


def is_pua(ch):
    cp = ord(ch)
    return any(lo <= cp <= hi for lo, hi in PUA_RANGES)


def is_combining(ch):
    return unicodedata.combining(ch) != 0


def charname(ch):
    try:
        return unicodedata.name(ch)
    except ValueError:
        return "<no Unicode name>"


def extract_pages(pdf):
    """Return {page_number: text}. Poppler pdftotext, one page at a time, UTF-8.

    `-enc UTF-8` is passed explicitly: relying on the extractor's default
    encoding is what made this function crash on a perfectly good PDF.
    """
    pages = {}
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "p.txt"
        n = page_count(pdf)
        for p in range(1, n + 1):
            subprocess.run(
                [PDFTOTEXT, "-f", str(p), "-l", str(p),
                 "-enc", "UTF-8", str(pdf), str(out)],
                check=True, capture_output=True,
            )
            pages[p] = out.read_text(encoding="utf-8")
    return pages


def page_count(pdf):
    r = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True)
    for line in r.stdout.splitlines():
        if line.startswith("Pages:"):
            return int(line.split()[1])
    # pdfinfo absent — fall back to pypdf
    import pypdf
    return len(pypdf.PdfReader(str(pdf)).pages)


def audit(pdf, inventory=False):
    pages = extract_pages(pdf)
    findings = defaultdict(list)   # class -> [(page, detail)]
    inv = Counter()

    for page, text in pages.items():
        for i, ch in enumerate(text):
            cp = ord(ch)
            if cp > 126:
                inv[ch] += 1
            if is_pua(ch):
                findings["PUA"].append((page, ch, context(text, i)))
            elif ch == "�":
                findings["REPL"].append((page, ch, context(text, i)))
            elif unicodedata.category(ch) in ("Cc", "Cf") and ch not in "\n\r\t\f":
                findings["CTRL"].append((page, ch, context(text, i)))
            elif is_combining(ch):
                # A combining mark must FOLLOW its base character. Two very
                # different things can go wrong, and lumping them together
                # hides the fix:
                #
                #   COMB    no base before the mark at all -- the mark was
                #           emitted BEFORE its base, so it lands on whatever
                #           came earlier and the base is left bare. This is
                #           the accent-before-base defect and it is a real failure.
                #
                #   COMBSP  the base IS before the mark, but whitespace sits
                #           between them. The ordering is correct; the gap is
                #           an extraction artifact of the accent being a
                #           separately positioned glyph. Reported, not fatal.
                prev = text[i - 1] if i else ""
                j = i - 1
                while j >= 0 and text[j] in " \t":
                    j -= 1
                base = text[j] if j >= 0 else ""
                has_base = bool(base) and not is_combining(base) \
                    and (base.isalpha() or unicodedata.category(base) == "Lo"
                         or 0x1D400 <= ord(base) <= 0x1D7FF)
                if has_base and j != i - 1:
                    findings["COMBSP"].append((page, ch, context(text, i)))
                elif prev in ("", " ", "\n", "\t") or is_combining(prev):
                    findings["COMB"].append((page, ch, context(text, i)))

    return findings, inv, len(pages)


def context(text, i, w=28):
    s = text[max(0, i - w): i + w].replace("\n", " ")
    return s


def report(pdf, findings, inv, npages, inventory=False):
    print("=" * 72)
    print(f"{pdf}  ({npages} pages)")
    print("=" * 72)

    if inventory:
        print("\nNon-ASCII glyph inventory:")
        for ch, n in sorted(inv.items(), key=lambda t: -t[1]):
            flag = " <-- PUA" if is_pua(ch) else (" <-- combining" if is_combining(ch) else "")
            print(f"   U+{ord(ch):04X}  x{n:<5d} {charname(ch)}{flag}")

    # COMBSP is reported but does NOT gate the build -- see the note printed
    # with it below.
    total = 0
    for cls, label in (
        ("PUA",  "Private Use Area codepoints — no meaning to assistive technology"),
        ("COMB", "Combining mark before its base character — AT reads the base bare"),
        ("REPL", "U+FFFD replacement character — real extraction/encoding failure"),
        ("CTRL", "Stray control/format character in the text layer"),
    ):
        hits = findings.get(cls, [])
        if not hits:
            continue
        total += len(hits)
        # group identical codepoints
        by_ch = defaultdict(list)
        for page, ch, ctx in hits:
            by_ch[ch].append((page, ctx))
        print(f"\n{cls} — {label}")
        for ch, occurrences in sorted(by_ch.items(), key=lambda t: -len(t[1])):
            pages = sorted({p for p, _ in occurrences})
            print(f"   U+{ord(ch):04X} {charname(ch)}  x{len(occurrences)}  page(s) {pages}")
            print(f"      e.g. {occurrences[0][1]!r}")

    spaced = findings.get("COMBSP", [])
    if spaced:
        by_ch = defaultdict(list)
        for page, ch, ctx in spaced:
            by_ch[ch].append((page, ctx))
        print("\nCOMBSP — combining mark correctly AFTER its base, but separated "
              "from it by whitespace (not gating)")
        for ch, occurrences in sorted(by_ch.items(), key=lambda t: -len(t[1])):
            pages = sorted({p for p, _ in occurrences})
            print(f"   U+{ord(ch):04X} {charname(ch)}  x{len(occurrences)}  page(s) {pages}")
            print(f"      e.g. {occurrences[0][1]!r}")
        print("   The ordering is correct, so this is not the accent-before-base defect. The gap "
              "is an\n   extraction artifact of the accent being a separately "
              "positioned glyph. In a\n   tagged build the MathML attached to each "
              "/Formula is what assistive technology\n   reads, so this does not "
              "reach a reader -- verify that with\n   tools/pdf_tag_audit.py, which "
              "fails if any formula lacks MathML.")

    if total == 0:
        print("\nNo gating text-layer defects found in the audited classes.")
    else:
        print(f"\n{total} occurrence(s) across "
              f"{len([c for c in findings if c != 'COMBSP' and findings[c]])} "
              "gating defect class(es).")
    return total


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdfs", nargs="+", type=Path)
    ap.add_argument("--inventory", action="store_true", help="list every non-ASCII glyph found")
    a = ap.parse_args()

    # This tool prints the codepoints it finds, so its OWN output must survive
    # the console. On Windows stdout defaults to cp1252 and every report
    # containing a Unicode-math character (U+1D45F MATHEMATICAL ITALIC SMALL R
    # and friends, which lua-unicode-math now emits) died with
    # UnicodeEncodeError inside the report function -- the tool crashed rather
    # than tell you what it found. backslashreplace is deliberate: an
    # unrepresentable character shows up as an escape, never silently mangled,
    # which is the whole premise of this file.
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    except AttributeError:      # Python < 3.7
        pass

    global PDFTOTEXT
    PDFTOTEXT = resolve_pdftotext()
    print(f"extractor: {PDFTOTEXT}")

    worst = 0
    for pdf in a.pdfs:
        if not pdf.exists():
            print(f"missing: {pdf}", file=sys.stderr)
            worst = max(worst, 1)
            continue
        findings, inv, npages = audit(pdf)
        worst = max(worst, 1 if report(pdf, findings, inv, npages, a.inventory) else 0)
        print()
    return worst


if __name__ == "__main__":
    sys.exit(main())
