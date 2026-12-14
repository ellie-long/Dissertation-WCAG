#!/usr/bin/env python3
"""source_diff.py: a plain line-by-line comparison of every LaTeX source file,
approved/ against working/, written for the student.

    python tools/source_diff.py <case> [--out FILE]

Writes cases/<case>/deliverables/SOURCE-DIFF.txt unless --out is given. It
reads both folders and changes neither. Compared: every .tex, .bib, .cls,
.sty and .bst file. This is a reading aid and not a proof: the proofs are
`ledger.py verify` and `final_check.py`.
"""
import argparse
import difflib
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXT = {".tex", ".bib", ".cls", ".sty", ".bst"}
RULE = "=" * 78 + "\n"


def tree(root):
    return {p.relative_to(root).as_posix(): p
            for p in root.rglob("*") if p.is_file() and p.suffix.lower() in EXT}


def lines(p):
    raw = p.read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    return text.splitlines(keepends=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("case")
    ap.add_argument("--out")
    a_ = ap.parse_args()
    case = ROOT / "cases" / a_.case
    approved, working = case / "approved", case / "working"
    for d in (approved, working):
        if not d.is_dir():
            sys.exit(f"source_diff: no folder cases/{a_.case}/{d.name}")

    a, w = tree(approved), tree(working)
    same, changed = [], []
    new, gone = sorted(set(w) - set(a)), sorted(set(a) - set(w))
    body = []
    for rel in sorted(set(a) & set(w)):
        if a[rel].read_bytes() == w[rel].read_bytes():
            same.append(rel)
            continue
        d = list(difflib.unified_diff(lines(a[rel]), lines(w[rel]),
                                      f"original/{rel}", f"accessible/{rel}", n=3))
        minus = sum(1 for x in d if x.startswith("-") and not x.startswith("---"))
        plus = sum(1 for x in d if x.startswith("+") and not x.startswith("+++"))
        changed.append((rel, minus, plus))
        body += [RULE, f"CHANGED FILE: {rel}\n", RULE] + d + ["\n"]
    for rel in new:
        lw = lines(w[rel])
        d = list(difflib.unified_diff([], lw, "(not in the original)", f"accessible/{rel}", n=0))
        body += [RULE, f"NEW FILE: {rel} ({len(lw)} lines, every line is an addition)\n", RULE] + d + ["\n"]

    head = [
        "Plain line-by-line comparison of the LaTeX source files\n",
        "=======================================================\n\n",
        f"Made {datetime.now():%Y-%m-%d %H:%M}. Left side (\"original\"): the approved source, untouched.\n",
        f"Right side (\"accessible\"): the source in {a_.case}-source-accessible.zip.\n",
        "Files compared: every .tex, .bib, .cls, .sty and .bst file.\n\n",
        "How to read it: a line starting with \"-\" is a line of the original; a line\n",
        "starting with \"+\" is the line in the accessible source. Lines starting with a\n",
        "space are unchanged lines shown for context. \"@@ -a,b +c,d @@\" gives the line\n",
        "numbers. A diff works on whole lines, so when text is inserted into the middle\n",
        "of a line, the old line appears with \"-\" and the new line with \"+\" even though\n",
        "nothing was removed; compare the pair to see that the original text is all\n",
        "still there. (VERIFICATION.md describes a stricter check of that.)\n\n",
        f"Files identical on both sides ({len(same)}):\n",
    ] + ([f"  {r}\n" for r in same] or ["  none\n"]) + [
        f"\nFiles that differ ({len(changed)}):\n",
    ] + ([f"  {r}   ({m} original line(s) shown with \"-\", {p} line(s) shown with \"+\")\n"
          for r, m, p in changed] or ["  none\n"]) + [
        f"\nFiles only in the accessible source ({len(new)}):\n",
    ] + ([f"  {r}\n" for r in new] or ["  none\n"]) + [
        f"\nFiles only in the original ({len(gone)}):\n",
    ] + ([f"  {r}\n" for r in gone] or ["  none\n"]) + [
        "\nNot compared here because they are not LaTeX text: images, PDFs, archives\n",
        "and font files. VERIFICATION.md and FINAL-CHECK.md cover those.\n\n",
    ]
    out = Path(a_.out) if a_.out else case / "deliverables" / "SOURCE-DIFF.txt"
    out.write_text("".join(head + body), encoding="utf-8", newline="\n")
    print(f"wrote {out.name}: {len(same)} identical, {len(changed)} differ, "
          f"{len(new)} new, {len(gone)} only in the original")
    if gone:
        print("WARNING: file(s) present in approved/ and missing from working/")


if __name__ == "__main__":
    main()
