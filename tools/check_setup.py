#!/usr/bin/env python3
"""check_setup.py: is this machine ready to run the pipeline?

    python tools/check_setup.py

Checks Python and its two libraries, the TeX engines and the tagging packages,
poppler, and git. Prints what is missing and what to do. Exit 1 if anything
REQUIRED is missing. See SETUP.md.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

ok = True


def line(status, name, detail=""):
    print(f"  [{status:^8}] {name:<28} {detail}")


def run(cmd):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        return (r.stdout or r.stderr).strip()
    except Exception:
        return ""


def which(name):
    hit = shutil.which(name)
    if hit:
        return hit
    cand = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/MiKTeX/miktex/bin/x64" / (name + ".exe")
    return str(cand) if cand.exists() else None


def need(name, required=True, hint=""):
    global ok
    hit = which(name)
    if hit:
        line("ok", name, hit)
    else:
        line("MISSING" if required else "optional", name, hint)
        ok = ok and not required
    return hit


print("Python")
line("ok" if sys.version_info >= (3, 9) else "OLD", "python", sys.version.split()[0] + "  " + sys.executable)
if sys.version_info < (3, 9):
    ok = False
for mod, pipname in (("pypdf", "pypdf"), ("PIL", "Pillow")):
    try:
        m = __import__(mod)
        line("ok", pipname, getattr(m, "__version__", ""))
    except ImportError:
        line("MISSING", pipname, f"pip install {pipname}")
        ok = False

print("TeX")
for eng in ("pdflatex", "lualatex"):
    if need(eng, hint="install TeX Live or MiKTeX, 2025 or later"):
        print(" " * 14 + run([which(eng), "--version"]).splitlines()[0])
need("latexmk", required=False, hint="convenient, not required")
need("biber", required=False, hint="needed only if the dissertation uses biblatex with biber")
kpse = which("kpsewhich")
if kpse:
    for pkg in ("tagpdf.sty", "latex-lab-testphase-math.sty", "luamml.sty", "lua-unicode-math.sty"):
        hit = run([kpse, pkg])
        if hit:
            line("ok", pkg, hit)
        else:
            line("MISSING", pkg, "update the TeX distribution; tagging needs a recent LaTeX")
            ok = False
else:
    line("MISSING", "kpsewhich", "cannot check for the tagging packages")
    ok = False

print("PDF tools (poppler)")
for tool in ("pdftoppm", "pdfinfo", "pdfimages", "pdffonts"):
    need(tool, required=(tool == "pdftoppm"), hint="install poppler (MiKTeX ships it; else poppler-utils / brew install poppler)")

print("Other")
need("git", hint="needed for per-chapter checkpoints")
need("verapdf", required=False, hint="PDF/UA validator, verapdf.org; without it that check is left to the student")

print()
print("READY" if ok else "NOT READY: resolve the MISSING items above (see SETUP.md)")
sys.exit(0 if ok else 1)
