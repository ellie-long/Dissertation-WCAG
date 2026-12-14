#!/usr/bin/env python3
"""figure_inventory.py: every picture in a LaTeX source tree, and whether it has alt text.

    python tools/figure_inventory.py cases/<case>/working/main.tex
    python tools/figure_inventory.py cases/<case>/working/main.tex --json out.json
    python tools/figure_inventory.py cases/<case>/working/main.tex --only chapters/ch3.tex

Why a SOURCE check: in a tagged PDF a picture with no alt text either vanishes
from the structure tree (a tikzpicture becomes an artifact, "decoration") or is
announced by its file name (an \\includegraphics). A PDF/UA validator passes
both. The only way to know how many figures the PDF should carry is to count
them in the source; give that number to `pdf_tag_audit.py --expect-figures`.

It follows \\input, \\include, \\subfile and \\import from the main file, strips
comments, and reports for each picture: file and line, the kind, the graphic's
file name, the enclosing float's \\caption and \\label, and whether an `alt=`
key (or an \\alt{} / \\pdftooltip wrapper) is present.

It reads; it never edits. It is a pattern match, not a TeX parser: pictures
produced by a student's own macro (\\myfig{...}) are found only if the macro
body is in the tree. Check the count against the List of Figures.

Exit status 1 if any picture lacks alt text.
"""
import argparse
import json
import re
import sys
from pathlib import Path

INCLUDE = re.compile(r"\\(?:input|include|subfile|subimport\s*\{[^}]*\}|import\s*\{[^}]*\})\s*\{([^}]+)\}")
PICTURE = re.compile(
    r"\\includegraphics\s*(\[[^\]]*\])?\s*\{([^}]*)\}"
    r"|\\begin\{(tikzpicture|circuitikz|pgfpicture|picture|overpic|axis|tikzcd|feynman)\}\s*(\[[^\]]*\])?"
    r"|\\(includesvg|includepdf|input)\s*(\[[^\]]*\])?\s*\{([^}]*\.(?:pgf|pdf_tex|tikz|svg))\}"
)
FLOAT_BEGIN = re.compile(r"\\begin\{(figure\*?|wrapfigure|subfigure|sidewaysfigure|table\*?|SCfigure)\}")


def strip_comments(text):
    out = []
    for line in text.splitlines():
        m = re.search(r"(?<!\\)(?:\\\\)*%", line)
        out.append(line[:m.end() - 1] if m else line)
    return "\n".join(out)


def braced(text, start):
    """Text of the brace group opening at or after start; '' if none."""
    i = text.find("{", start)
    if i < 0:
        return ""
    depth, j = 0, i
    while j < len(text):
        c = text[j]
        if c == "\\":
            j += 2
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return text[i + 1:j]
        j += 1
    return ""


def collect(main: Path):
    """Yield (path, text) for the main file and everything it pulls in, in order."""
    seen, order = set(), []

    def visit(path: Path):
        path = path if path.suffix else path.with_suffix(".tex")
        key = path.resolve()
        if key in seen or not path.is_file():
            return
        seen.add(key)
        raw = path.read_bytes()
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            text = raw.decode("latin-1")
        text = strip_comments(text)
        order.append((path, text))
        for m in INCLUDE.finditer(text):
            target = m.group(1).strip()
            for base in (main.parent, path.parent):
                cand = base / target
                if cand.is_file() or cand.with_suffix(".tex").is_file():
                    visit(cand)
                    break

    visit(main)
    return order


def enclosing_float(text, pos):
    """(caption, label) of the float around pos, or ('', '')."""
    begin = None
    for m in FLOAT_BEGIN.finditer(text, 0, pos):
        begin = m
    if not begin:
        return "", ""
    env = begin.group(1)
    end = text.find(f"\\end{{{env}}}", begin.end())
    if end < 0 or end < pos:
        if end < pos and end >= 0:
            return "", ""
        end = len(text)
    body = text[begin.end():end]
    cap = ""
    cm = re.search(r"\\caption\*?\s*(\[[^\]]*\])?\s*(?=\{)", body)
    if cm:
        cap = " ".join(braced(body, cm.end()).split())
    lm = re.search(r"\\label\{([^}]*)\}", body)
    return cap, (lm.group(1) if lm else "")


def inventory(main: Path, only=None):
    rows = []
    for path, text in collect(main):
        rel = path.relative_to(main.parent).as_posix() if main.parent in path.parents or path.parent == main.parent else str(path)
        if only and rel != only:
            continue
        for m in PICTURE.finditer(text):
            if m.group(2) is not None:
                kind, opts, name = "includegraphics", m.group(1) or "", m.group(2)
            elif m.group(3):
                kind, opts, name = m.group(3), m.group(4) or "", ""
                if kind == "axis":      # an axis lives inside a tikzpicture already counted
                    continue
            else:
                if m.group(5) == "input" and not m.group(7):
                    continue
                kind, opts, name = m.group(5), m.group(6) or "", m.group(7) or ""
            line = text.count("\n", 0, m.start()) + 1
            before = text[max(0, m.start() - 200):m.start()]
            has_alt = bool(re.search(r"\balt\s*=", opts)) or bool(re.search(r"\\(?:alt|pdftooltip)\s*\{?\s*$", before))
            # a tikzpicture's options can run over several lines
            if not has_alt and kind != "includegraphics":
                has_alt = bool(re.search(r"\balt\s*=", text[m.start():m.start() + 600].split("]")[0]))
            cap, label = enclosing_float(text, m.start())
            rows.append({"file": rel, "line": line, "kind": kind, "graphic": name,
                         "caption": cap, "label": label, "alt": has_alt})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("main", type=Path)
    ap.add_argument("--only", default=None, help="limit to one included file (path relative to the main file)")
    ap.add_argument("--json", type=Path, default=None)
    a = ap.parse_args()
    rows = inventory(a.main, a.only)
    if a.json:
        a.json.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    missing = [r for r in rows if not r["alt"]]
    print(f"pictures: {len(rows)}   with alt: {len(rows) - len(missing)}   without: {len(missing)}")
    print("| file:line | kind | graphic | label | alt | caption (start) |")
    print("|---|---|---|---|---|---|")
    for r in rows:
        print(f"| {r['file']}:{r['line']} | {r['kind']} | {r['graphic']} | {r['label']} | "
              f"{'yes' if r['alt'] else 'NO'} | {r['caption'][:70]} |")
    sys.exit(1 if missing else 0)


if __name__ == "__main__":
    main()
