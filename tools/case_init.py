#!/usr/bin/env python3
"""case_init.py: open a new dissertation case.

Two ways in.

A. You copy the files yourself (two folders):

    python tools/case_init.py <case> --empty
        creates cases/<case>/ with empty folders:
            approved/           the untouched original. Copy the thesis here.
            working/            the copy that will be edited. Copy the SAME files here.
            original-recheck/   leave empty until the work is finished (see final_check.py)
    ...copy the thesis into approved/ and into working/...
    python tools/case_init.py <case> --seal [--pdf main.pdf]
        checks that the two copies are identical, hashes approved/ into
        MANIFEST.sha256, locks it read-only, creates the empty change ledger
        and checkpoint file, and commits the starting point.

B. Hand over one upload folder and let the tool make both copies:

    python tools/case_init.py <case> <path-to-upload-folder> [--pdf approved.pdf]

Either way the result is

    cases/<case>/
        approved/          byte-for-byte copy of the thesis. NEVER edited.
        working/           the only place edits happen, and only through tools/ledger.py
        original-recheck/  for a fresh copy of the original at the end (final_check.py)
        build/             scratch for every compile
        reports/           agent reports, one folder per chapter
        deliverables/      what goes back to the student
        ledger-files/      contents of files the ledger adds
        changes.json       the change ledger
        state.json         the checkpoint file (tools/state.py)
        MANIFEST.sha256    sha256 of every file under approved/

cases/<case>/ is its own local git repository with no remote. Student work is
never pushed anywhere.

--pdf names the committee-approved PDF. In mode A it is a path relative to
approved/; if omitted and exactly one PDF sits at the top of approved/, that
one is used. In mode B it may be a file outside the upload folder; it is
copied in as _approved.pdf.
"""
import argparse
import filecmp
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUBDIRS = ("build", "reports", "deliverables", "ledger-files", "original-recheck")

HOWTO = """# Case folder: how to use it

1. Copy the complete thesis (every file needed to compile it, and the
   committee-approved PDF) into `approved/`. This is the untouched original.
2. Copy the same files into `working/`. This is the copy that gets edited.
3. Tell Claude "seal the case", or run
   `python tools/case_init.py {case} --seal`.
   From then on `approved/` is locked and `working/` changes only through the
   change ledger.
4. When the work is finished, copy the original thesis files again, fresh from
   wherever you keep them, into `original-recheck/`, and tell Claude "run the
   final check", or run `python tools/final_check.py {case}`.
   It confirms that `approved/` never changed, and that the edited files
   contain every character of your original, in order, with nothing altered,
   removed or commented out.

Do not edit anything in `approved/` or `working/` by hand after sealing.
"""


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def files_under(root: Path):
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())


def seal(case: Path, name: str, pdf_rel: str):
    approved, working = case / "approved", case / "working"
    lines = []
    for rel in files_under(approved):
        p = approved / rel
        lines.append(f"{sha256(p)}  {rel}")
        os.chmod(p, stat.S_IREAD)
    (case / "MANIFEST.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8")

    now = datetime.now().isoformat(timespec="seconds")
    (case / "changes.json").write_text(
        json.dumps({"case": name, "created": now, "entries": []}, indent=2), encoding="utf-8")
    (case / "state.json").write_text(
        json.dumps({"case": name, "created": now, "approved_pdf": pdf_rel, "chapters": [],
                    "stages": {}, "log": []}, indent=2), encoding="utf-8")
    (case / ".gitignore").write_text("build/\nworking.bak-*/\n", encoding="utf-8")

    try:
        subprocess.run(["git", "init", "-q"], cwd=case, check=True)
        # Never let git rewrite line endings in a student's files.
        subprocess.run(["git", "config", "core.autocrlf", "false"], cwd=case, check=True)
        (case / ".gitattributes").write_text("* -text\n", encoding="utf-8")
        subprocess.run(["git", "add", "-A"], cwd=case, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "intake: approved copy, manifest, empty ledger"],
                       cwd=case, check=True)
        print("git      : case repository created, intake committed (local only, no remote)")
    except Exception as e:  # git is a convenience here, not a requirement
        print(f"git      : could not create the case repository ({e}); continuing without checkpoint commits")

    print(f"case     : {case}")
    print(f"approved : {len(lines)} files, read-only, hashed into MANIFEST.sha256")
    print(f"pdf      : {pdf_rel or 'NOT IDENTIFIED: pass --pdf, the pipeline needs the approved PDF'}")
    print("next     : the remediate-dissertation skill, Phase 0")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("case")
    ap.add_argument("upload", type=Path, nargs="?")
    ap.add_argument("--empty", action="store_true")
    ap.add_argument("--seal", action="store_true")
    ap.add_argument("--pdf", default=None)
    a = ap.parse_args()
    case = ROOT / "cases" / a.case
    approved, working = case / "approved", case / "working"

    if a.empty:
        if case.exists():
            sys.exit(f"case_init: {case} already exists.")
        for d in ("approved", "working") + SUBDIRS:
            (case / d).mkdir(parents=True)
        (case / "HOW-TO.md").write_text(HOWTO.format(case=a.case), encoding="utf-8")
        print(f"created {case}")
        print("  approved/           copy the untouched thesis here")
        print("  working/            copy the same files here")
        print("  original-recheck/   leave empty until the work is finished")
        print(f"then: python tools/case_init.py {a.case} --seal")
        return

    if a.seal:
        if (case / "changes.json").exists():
            sys.exit("case_init: this case is already sealed.")
        if not approved.is_dir() or not working.is_dir():
            sys.exit(f"case_init: {case} has no approved/ and working/ (run --empty first).")
        fa, fw = files_under(approved), files_under(working)
        if not fa:
            sys.exit("case_init: approved/ is empty. Copy the thesis into it first.")
        problems = [f"only in approved/: {r}" for r in sorted(set(fa) - set(fw))]
        problems += [f"only in working/ : {r}" for r in sorted(set(fw) - set(fa))]
        problems += [f"differs          : {r}" for r in sorted(set(fa) & set(fw))
                     if not filecmp.cmp(approved / r, working / r, shallow=False)]
        if problems:
            print("case_init: approved/ and working/ must start out identical. They are not:")
            for p in problems[:60]:
                print("  " + p)
            sys.exit(1)
        if not any(r.lower().endswith(".tex") for r in fa):
            sys.exit("case_init: no .tex file found in approved/. This pipeline needs the LaTeX source.")
        pdf_rel = a.pdf
        if pdf_rel and not (approved / pdf_rel).is_file():
            sys.exit(f"case_init: --pdf {pdf_rel} is not a file inside approved/")
        if not pdf_rel:
            top = [r for r in fa if "/" not in r and r.lower().endswith(".pdf")]
            pdf_rel = top[0] if len(top) == 1 else ""
        for d in SUBDIRS:
            (case / d).mkdir(exist_ok=True)
        seal(case, a.case, pdf_rel)
        return

    if a.upload is None:
        ap.error("give an upload folder, or use --empty / --seal")
    if case.exists():
        sys.exit(f"case_init: {case} already exists. Refusing to overwrite a case.")
    if not a.upload.is_dir():
        sys.exit(f"case_init: {a.upload} is not a folder.")
    case.mkdir(parents=True)
    shutil.copytree(a.upload, approved)
    pdf_rel = ""
    if a.pdf:
        src = Path(a.pdf)
        if (approved / a.pdf).is_file():
            pdf_rel = a.pdf
        elif src.is_file():
            shutil.copyfile(src, approved / "_approved.pdf")
            pdf_rel = "_approved.pdf"
        else:
            sys.exit(f"case_init: --pdf {a.pdf} not found")
    else:
        top = [r for r in files_under(approved) if "/" not in r and r.lower().endswith(".pdf")]
        pdf_rel = top[0] if len(top) == 1 else ""
    shutil.copytree(approved, working)
    for d in SUBDIRS:
        (case / d).mkdir()
    (case / "HOW-TO.md").write_text(HOWTO.format(case=a.case), encoding="utf-8")
    seal(case, a.case, pdf_rel)


if __name__ == "__main__":
    main()
