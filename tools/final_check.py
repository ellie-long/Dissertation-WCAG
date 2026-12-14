#!/usr/bin/env python3
"""final_check.py: the last check before a dissertation goes back to the student.

    python tools/final_check.py <case> [--fresh FOLDER] [--pdf-original A.pdf --pdf-edited B.pdf]

Run it after the faculty lead has copied the original thesis files again,
fresh from wherever they are kept, into cases/<case>/original-recheck/
(or names another folder with --fresh).

It answers one question from four directions: does the edited thesis still
contain everything the committee approved, unaltered?

  1 ORIGINAL   The fresh copy is identical to approved/ (the copy locked at
               intake). So approved/ did not change during the work, and the
               fresh copy is the same thesis the work started from.
  2 REPLAY     Applying the change ledger to the FRESH copy reproduces the
               edited files byte for byte. Nothing was changed off the record.
  3 PRESERVED  Independently of the ledger: every character of every original
               text file is still present in the edited file, in order. The
               only differences are insertions. Nothing altered, nothing
               removed.
  4 LIVE       The same comparison after stripping TeX comments from both
               sides. Text that was commented out disappears from the stripped
               edited file and fails here, even though check 3 would still see
               its characters. Inserted code that can switch content off or
               redefine it without a comment sign (\\iffalse, \\renewcommand,
               \\endinput, ...) is listed for a person to read.
  5 PDF        (when both PDFs are available) fidelity_check.py: same words in
               the same order, same embedded images. Content that no longer
               prints fails here whatever the source looks like.

Checks 3 and 4 do not trust the ledger: a recorded change that comments out a
paragraph passes check 2 and fails check 4.

Binary files (figures above all) must be byte-identical. Files that exist only
in the edited tree are listed; TeX auxiliary files are ignored.

Writes deliverables/FINAL-CHECK.md. Exit code 1 unless every check passes.
REVIEW items do not fail the run by themselves; they must be read and signed
off by a person.
"""
import argparse
import difflib
import filecmp
import json
import re
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger as L  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def shown(p):
    """A path as written into the report: from the project folder down, never
    the machine's full path (the report goes to the student)."""
    try:
        return (Path(ROOT.name) / Path(p).resolve().relative_to(ROOT)).as_posix()
    except ValueError:
        return Path(p).name

# Inserted code that can hide, disable or redefine existing content. Not
# forbidden (a recorded fix may legitimately redefine a macro), but every hit
# is shown to a person.
RISKY = re.compile(
    r"\\(?:iffalse|if0|iftrue|else|fi|begin\s*\{comment\}|end\s*\{document\}|endinput|bye|stop"
    r"|let|def|edef|gdef|xdef|renewcommand|renewenvironment|RenewDocumentCommand"
    r"|RenewDocumentEnvironment|providecommand|DeclareRobustCommand|includeonly|excludeonly"
    r"|nofiles|phantom|hphantom|vphantom|color\s*\{white\}|textcolor\s*\{white\}"
    r"|setbox|ignorespaces|gobble|@gobble|comment|excludecomment|includecomment)(?![A-Za-z@])"
)


def read_text(path: Path):
    """(text, None) for a text file, (None, reason) for a binary one."""
    raw = path.read_bytes()
    if b"\x00" in raw[:8192]:
        return None
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


def is_tex_like(rel: str) -> bool:
    return Path(rel).suffix.lower() in {".tex", ".sty", ".cls", ".ltx", ".tikz", ".pgf", ".def", ".clo", ".bbx", ".cbx"}


def strip_comments(text: str) -> str:
    """Remove TeX comments. A % ends the line unless escaped; the newline after
    a comment is kept so line structure survives."""
    out = []
    for line in text.split("\n"):
        m = re.search(r"(?<!\\)(?:\\\\)*%", line)
        out.append(line[:m.end() - 1].rstrip() if m else line.rstrip())
    return "\n".join(out)


def split_block(old: str, new: str):
    """Return (removed, inserted) lists of text runs that turn old into new.
    removed is empty exactly when new is old plus pure insertions (as far as
    this alignment can tell)."""
    if old == new:
        return [], []
    # common prefix and suffix
    i = 0
    n = min(len(old), len(new))
    while i < n and old[i] == new[i]:
        i += 1
    j = 0
    while j < n - i and old[len(old) - 1 - j] == new[len(new) - 1 - j]:
        j += 1
    o_mid, n_mid = old[i:len(old) - j], new[i:len(new) - j]
    if not o_mid:
        return [], [n_mid]
    if not n_mid:
        return [o_mid], []
    removed, inserted = [], []
    sm = difflib.SequenceMatcher(None, o_mid, n_mid, autojunk=False)
    for tag, a1, a2, b1, b2 in sm.get_opcodes():
        if tag in ("delete", "replace"):
            removed.append(o_mid[a1:a2])
        if tag in ("insert", "replace"):
            inserted.append(n_mid[b1:b2])
    return removed, inserted


def compare_text(old: str, new: str):
    """Line-aligned comparison. Returns (removed, inserted): lists of
    (line_number_in_new, text)."""
    a, b = old.split("\n"), new.split("\n")
    removed, inserted = [], []
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    for tag, a1, a2, b1, b2 in sm.get_opcodes():
        if tag == "equal":
            continue
        rem, ins = split_block("\n".join(a[a1:a2]), "\n".join(b[b1:b2]))
        if tag == "insert":
            rem, ins = [], ["\n".join(b[b1:b2])]
        removed += [(b1 + 1, r) for r in rem if r.strip() or r]
        inserted += [(b1 + 1, s) for s in ins if s]
    return removed, inserted


def show(text: str, width=220) -> str:
    t = text.replace("\n", " \u23ce ")
    return t if len(t) <= width else t[:width] + " ..."


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("case")
    ap.add_argument("--fresh", type=Path, default=None,
                    help="folder holding the fresh copy of the original (default: cases/<case>/original-recheck)")
    ap.add_argument("--pdf-original", type=Path, default=None)
    ap.add_argument("--pdf-edited", type=Path, default=None)
    a = ap.parse_args()

    case = L.case_dir(a.case)
    fresh = a.fresh or (case / "original-recheck")
    working = case / "working"
    approved = case / "approved"
    out = [f"# Final check: {a.case}", "", f"Run {datetime.now():%Y-%m-%d %H:%M}.",
           f"Fresh copy of the original: `{shown(fresh)}`", ""]
    verdicts = {}

    if not fresh.is_dir() or not any(fresh.rglob("*")):
        sys.exit(f"final_check: {fresh} is empty. Copy the original thesis files into it first "
                 "(fresh, from wherever the original is kept), then run this again.")

    # ---- 1 ORIGINAL: fresh copy == approved/ == intake manifest
    probs = L.check_manifest(case)
    ff = {p.relative_to(fresh).as_posix() for p in fresh.rglob("*") if p.is_file()}
    fa = {p.relative_to(approved).as_posix() for p in approved.rglob("*") if p.is_file()}
    probs += [f"only in the fresh copy: {r}" for r in sorted(ff - fa)]
    probs += [f"missing from the fresh copy: {r}" for r in sorted(fa - ff)]
    probs += [f"fresh copy differs from approved/: {r}" for r in sorted(ff & fa)
              if not filecmp.cmp(fresh / r, approved / r, shallow=False)]
    verdicts["1 ORIGINAL"] = not probs
    out += ["## 1 ORIGINAL: the untouched copy never changed", "",
            f"- {len(fa)} files in approved/, {len(ff)} in the fresh copy",
            f"- VERDICT: {'PASS' if not probs else 'FAIL'}"] + [f"    - {p}" for p in probs[:80]] + [""]
    if probs:
        out += ["A difference here means either approved/ was altered after intake, or the fresh",
                "copy is not the same version of the thesis the work started from. Settle which",
                "before trusting anything below.", ""]

    # ---- 2 REPLAY: fresh + ledger == working
    ledger = L.load(case)
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / "replay"
        try:
            L.replay(case, dest, ledger, source=fresh)
            rp = L.compare_trees(dest, working)
        except ValueError as err:
            rp = [f"REPLAY FAILED: {err}"]
    verdicts["2 REPLAY"] = not rp
    out += ["## 2 REPLAY: fresh original + recorded changes = edited files", "",
            f"- {len(ledger['entries'])} recorded changes",
            f"- VERDICT: {'PASS' if not rp else 'FAIL'}"] + [f"    - {p}" for p in rp[:80]] + [""]

    # ---- 3 PRESERVED and 4 LIVE
    fw = {p.relative_to(working).as_posix() for p in working.rglob("*") if p.is_file()}
    missing = sorted(ff - fw)
    added = sorted(r for r in fw - ff if not L.is_aux(r))
    p3, p4, review, changed_files, n_ins = [], [], [], [], 0
    p3 += [f"{r}: file is missing from the edited tree" for r in missing]
    for rel in sorted(ff & fw):
        if filecmp.cmp(fresh / rel, working / rel, shallow=False):
            continue
        old, new = read_text(fresh / rel), read_text(working / rel)
        if old is None or new is None:
            p3.append(f"{rel}: BINARY FILE CHANGED (figures and other binary files must be identical)")
            continue
        changed_files.append(rel)
        removed, inserted = compare_text(old, new)
        n_ins += len(inserted)
        for line, text in removed:
            p3.append(f"{rel}:{line}: original text altered or removed: `{show(text)}`")
        if is_tex_like(rel):
            removed_live, _ = compare_text(strip_comments(old), strip_comments(new))
            for line, text in removed_live:
                if text.strip():
                    p4.append(f"{rel}:~{line}: original text no longer active (commented out, or altered): `{show(text)}`")
            for line, text in inserted:
                live = strip_comments(text)
                for m in RISKY.finditer(live):
                    review.append(f"{rel}:{line}: inserted `{m.group(0)}` in: `{show(text, 160)}`")
    for rel in added:
        text = read_text(working / rel)
        if text is not None and is_tex_like(rel):
            live = strip_comments(text)  # keeps one output line per input line
            for m in RISKY.finditer(live):
                line = live.count("\n", 0, m.start()) + 1
                review.append(f"{rel}:{line} (new file): `{m.group(0)}`")
    verdicts["3 PRESERVED"] = not p3
    verdicts["4 LIVE"] = not p4
    out += ["## 3 PRESERVED: every original character is still there, in order", "",
            f"- files that differ from the original: {len(changed_files)}"
            + (f" ({', '.join(changed_files[:30])})" if changed_files else ""),
            f"- insertions found: {n_ins}",
            f"- files only in the edited tree: {len(added)}" + (f" ({', '.join(added[:30])})" if added else ""),
            f"- VERDICT: {'PASS' if not p3 else 'FAIL'}"] + [f"    - {p}" for p in p3[:120]] + [""]
    out += ["## 4 LIVE: nothing original was commented out or switched off", "",
            f"- VERDICT: {'PASS' if not p4 else 'FAIL'}"] + [f"    - {p}" for p in p4[:120]] + ["",
            f"- REVIEW items (inserted code that can disable or redefine content; a person must read each): {len(review)}"]
    out += [f"    - {r}" for r in review[:200]] + [""]

    # ---- 5 PDF
    state = json.loads((case / "state.json").read_text(encoding="utf-8"))
    pdf_o = a.pdf_original or ((fresh / state["approved_pdf"]) if state.get("approved_pdf") else None)
    pdf_e = a.pdf_edited
    if pdf_e is None:
        cands = sorted((case / "deliverables").glob("*-accessible.pdf"))
        pdf_e = cands[0] if cands else None
    out += ["## 5 PDF: same words, same figures", ""]
    if pdf_o and pdf_e and Path(pdf_o).is_file() and Path(pdf_e).is_file():
        rep = case / "deliverables" / "FINAL-CHECK-pdf.md"
        r = subprocess.run([sys.executable, str(Path(__file__).parent / "fidelity_check.py"),
                            str(pdf_o), str(pdf_e), "--raster", "--out", str(rep)],
                           capture_output=True, text=True)
        verdicts["5 PDF"] = r.returncode == 0
        out += [f"- original: `{shown(pdf_o)}`", f"- edited: `{shown(pdf_e)}`",
                f"- VERDICT: {'PASS' if r.returncode == 0 else 'FAIL'} (details in `{rep.name}`)", ""]
    else:
        verdicts["5 PDF"] = None
        out += ["- NOT RUN: need both PDFs (pass --pdf-original and --pdf-edited).",
                "  Until this runs, the check covers the source files only.", ""]

    failed = [k for k, v in verdicts.items() if v is False]
    notrun = [k for k, v in verdicts.items() if v is None]
    if failed:
        overall = "FAIL (" + ", ".join(failed) + ")"
    elif notrun:
        overall = "INCOMPLETE: source checks pass, " + ", ".join(notrun) + " not run"
    else:
        overall = "PASS"
    if review and not failed:
        overall += f", with {len(review)} REVIEW item(s) to be read by a person"
    out += ["## Overall", "", f"VERDICT : {overall}"]
    report = case / "deliverables" / "FINAL-CHECK.md"
    report.parent.mkdir(exist_ok=True)
    report.write_text("\n".join(out) + "\n", encoding="utf-8")
    for k, v in verdicts.items():
        print(f"  {k:<12} {'PASS' if v else 'not run' if v is None else 'FAIL'}")
    print(f"  REVIEW items {len(review)}")
    print(f"VERDICT : {overall}")
    print(f"report  : {report}")
    sys.exit(1 if failed or notrun else 0)


if __name__ == "__main__":
    main()
