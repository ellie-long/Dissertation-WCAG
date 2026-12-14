#!/usr/bin/env python3
"""make_share_copy.py: a clean zip of this project to give to a colleague.

    python tools/make_share_copy.py [OUTPUT.zip]

Copying or zipping the project folder by hand would also hand over every
student dissertation under cases/, and your machine's settings. This makes a
zip that leaves out:

    cases/*                      student work (an empty cases/ folder is kept)
    CLAUDE.local.md              facts about YOUR computer; wrong on anyone else's
    .claude/settings.local.json  your personal Claude Code settings
    .claude/reference/source-project-records/   background records of the source project
    .git/                        version history
    __pycache__, *.pyc, TeX build litter

Default output: ../Dissertation-WCAG-share-YYYYMMDD.zip, beside the project
folder. The contents are listed at the end so you can see nothing private went
in.
"""
import sys
import zipfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOP = "Dissertation-WCAG"

SKIP_DIRS = {".git", "__pycache__", "source-project-records"}
SKIP_FILES = {"CLAUDE.local.md", "settings.local.json"}
SKIP_SUFFIXES = {".pyc", ".aux", ".log", ".toc", ".out", ".synctex.gz", ".fls", ".fdb_latexmk"}


def wanted(rel: Path) -> bool:
    parts = rel.parts
    if parts[0] == "cases":
        return rel.as_posix() == "cases/.gitkeep"
    if any(p in SKIP_DIRS for p in parts):
        return False
    if rel.name in SKIP_FILES or rel.suffix in SKIP_SUFFIXES:
        return False
    return True


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT.parent / f"{TOP}-share-{date.today():%Y%m%d}.zip"
    files = sorted(p for p in ROOT.rglob("*") if p.is_file() and wanted(p.relative_to(ROOT)))
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            z.write(p, f"{TOP}/{p.relative_to(ROOT).as_posix()}")
    with zipfile.ZipFile(out) as z:
        names = z.namelist()
    leaked = [n for n in names if n.startswith(f"{TOP}/cases/") and not n.endswith(".gitkeep")]
    if leaked or any(n.endswith("CLAUDE.local.md") for n in names):
        out.unlink()
        sys.exit("make_share_copy: private files would have been included; nothing written. " + str(leaked[:5]))
    tops = {}
    for n in names:
        key = "/".join(n.split("/")[1:3]) if n.count("/") > 2 else n.split("/", 1)[1]
        tops[key] = tops.get(key, 0) + 1
    print(f"wrote {out}  ({len(names)} files, {out.stat().st_size / 1e6:.1f} MB)")
    for k in sorted(tops):
        print(f"  {k:<44} {tops[k] if tops[k] > 1 else ''}")
    print("left out: cases/ contents, CLAUDE.local.md, source-project-records/, .git/")


if __name__ == "__main__":
    main()
