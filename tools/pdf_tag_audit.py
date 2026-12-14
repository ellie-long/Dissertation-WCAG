#!/usr/bin/env python3
"""
pdf_tag_audit.py — audit a PDF's tag structure the way assistive technology uses it.

Why this exists
---------------
`tools/pdf_text_audit.py` answers "are the right characters in the text layer?".
That is necessary and not sufficient. A screen reader on a tagged PDF does not
read the text layer at all — it walks the **structure tree**: headings, lists,
figures, formulas, and the alt text and MathML hanging off them. A document can
have a flawless text layer and still be unusable, and it can pass a PDF/UA
validator while hiding content from AT entirely.

That last point is the trap this tool is built around. When
one document was first built tagged, veraPDF returned
`PASS ua2` — while **all eleven figures were tagged as artifacts**, i.e. marked
"decoration, ignore me". veraPDF was right: an artifact legitimately needs no
alt text. But a reader using a screen reader would have been told nothing at
all about diagrams whose geometry *is* the physics. A validator checks
that the rules are obeyed; it cannot check that the document says anything.

So this tool asserts the things a validator will not:

  TAGGED     /MarkInfo /Marked true and a /StructTreeRoot actually present.
  LANG       catalog /Lang set (WCAG 3.1.1), and a non-empty /Title (2.4.2).
  FIGURES    every drawn picture reachable as a /Figure with a non-empty /Alt.
             Counted against the number of pictures the SOURCE contains, passed
             in with --expect-figures, because a figure silently demoted to an
             artifact vanishes from the tree and cannot be counted from the PDF
             alone. This is the check that would have caught the case above.
  MATH       /Formula elements carry an /AF MathML attachment, not merely TeX
             source. luamml writes MathML on one pass and attaches it on the
             next, so a single-pass build yields formulas with no math
             accessibility — silently. (Run at least three passes.)
  HEADINGS   heading levels descend without skipping (WCAG 1.3.1, 2.4.6).

Exit code is 1 if any assertion fails, so it can gate a build.

DO NOT AUDIT TeX MATH WITH pdftotext
------------------------------------
It will tell you that Greek letters, math variables and operators are missing
from the text layer. They are not. This false alarm has been raised three
separate times by careful reviewers, so it is written down here once:

    $ pdftotext document.pdf -                        ->  "2 F capacitor"
    $ pdftotext -enc UTF-8 ... | cat -A               ->  "2 M-mM- M-5M-mM-<M-^G F"
    $ python -c "...pypdf..."                         ->  "2 𝜇 F capacitor"

The bytes `ed a0 b5 ed bc 87` decode to U+D835 + U+DF07 — a surrogate *pair*,
encoded as two separate three-byte sequences. That is CESU-8, not UTF-8. The
pair resolves to **U+1D707 MATHEMATICAL ITALIC SMALL MU**, which is exactly the
right codepoint for an italic math mu and is what a screen reader wants.

The cause is that every Mathematical Alphanumeric Symbol (U+1D400–U+1D7FF) is
*astral* — above U+FFFF — and pdftotext cannot represent astral characters: it
drops them in its default encoding and emits invalid CESU-8 under `-enc UTF-8`.
Since TeX sets nearly all math in that block, pdftotext appears to eat the
mathematics of a document wholesale.

Use `pypdf`'s `extract_text()` for the text layer, and this tool plus
`--html` for the structure tree and MathML. Both handle astral characters.

Note also that math does not reach assistive technology through the text layer
at all — it arrives as MathML on the /Formula elements, which `--html` dumps.

Usage
-----
    python tools/pdf_tag_audit.py FILE.pdf [FILE2.pdf ...]
    python tools/pdf_tag_audit.py --expect-figures 6 FILE.pdf
    python tools/pdf_tag_audit.py --tree FILE.pdf      # dump the structure tree

Companion to pdf_text_audit.py; run both.
"""

import argparse
import sys
import textwrap
from collections import Counter
from pathlib import Path

try:
    import pypdf
    from pypdf.generic import ArrayObject, DictionaryObject
except ImportError:
    sys.exit("pdf_tag_audit: pypdf is required (pip install pypdf)")


# LaTeX emits its own namespaced role names; these are the ones that matter here
# and what they mean once the RoleMap resolves them to standard PDF roles.
HEADING_TAGS = {"/chapter", "/section", "/subsection", "/subsubsection",
                "/H1", "/H2", "/H3", "/H4", "/H5", "/H6", "/Title"}
HEADING_LEVEL = {
    "/Title": 1, "/H1": 1, "/chapter": 1,
    "/H2": 2, "/section": 2,
    "/H3": 3, "/subsection": 3,
    "/H4": 4, "/subsubsection": 4,
    "/H5": 5, "/H6": 6,
}


def walk(node, visit, depth=0):
    """Depth-first walk of a structure tree, calling visit(dict, depth)."""
    obj = node.get_object()
    if isinstance(obj, ArrayObject):
        for kid in obj:
            walk(kid, visit, depth)
        return
    if not isinstance(obj, DictionaryObject):
        return
    visit(obj, depth)
    kids = obj.get("/K")
    if kids is None or isinstance(kids, int):
        return
    walk(kids, visit, depth + 1)


def collect(reader):
    root = reader.trailer["/Root"]
    info = {
        "marked": bool((root.get("/MarkInfo") or {}).get("/Marked", False)),
        "structtree": "/StructTreeRoot" in root,
        "lang": str(root.get("/Lang")) if root.get("/Lang") else None,
        "title": None,
        "tags": Counter(),
        "figures": [],       # (has_alt, alt_text)
        "formulas": [],      # set of /Desc strings on attached files
        "headings": [],      # ordered list of levels
    }
    try:
        md = reader.metadata
        if md and md.get("/Title"):
            info["title"] = str(md.get("/Title"))
    except Exception:
        pass

    if not info["structtree"]:
        return info

    st = root["/StructTreeRoot"].get_object()

    def visit(o, depth):
        s = str(o.get("/S")) if o.get("/S") else None
        if not s:
            return
        info["tags"][s] += 1
        if s == "/Figure":
            alt = o.get("/Alt")
            info["figures"].append((bool(alt and str(alt).strip()),
                                    str(alt) if alt else ""))
        elif s == "/Formula":
            descs = set()
            for af in (o.get("/AF") or []):
                d = af.get_object().get("/Desc")
                if d:
                    descs.add(str(d))
            info["formulas"].append(descs)
        if s in HEADING_TAGS:
            info["headings"].append(HEADING_LEVEL.get(s, 9))

    walk(st.get("/K"), visit)
    return info


def audit(path, expect_figures=None):
    reader = pypdf.PdfReader(str(path))
    i = collect(reader)
    fails = []

    if not i["marked"] or not i["structtree"]:
        fails.append("TAGGED: no structure tree "
                     f"(/Marked={i['marked']}, /StructTreeRoot={i['structtree']})")
    if not i["lang"]:
        fails.append("LANG: catalog /Lang is unset (WCAG 3.1.1)")
    if not i["title"]:
        fails.append("LANG: Info /Title is empty (WCAG 2.4.2)")

    n_fig = len(i["figures"])
    n_alt = sum(1 for has, _ in i["figures"] if has)
    if n_fig and n_alt < n_fig:
        fails.append(f"FIGURES: {n_fig - n_alt} of {n_fig} /Figure elements "
                     "have no /Alt (WCAG 1.1.1)")
    if expect_figures is not None and n_fig < expect_figures:
        fails.append(
            f"FIGURES: source has {expect_figures} picture(s) but only {n_fig} "
            f"reached the structure tree as /Figure. The missing "
            f"{expect_figures - n_fig} are tagged as artifacts and are INVISIBLE "
            "to assistive technology -- a PDF/UA validator will not flag this."
        )

    n_math = len(i["formulas"])
    n_mathml = sum(1 for d in i["formulas"]
                   if any("mathml" in x.lower() for x in d))
    if n_math and n_mathml == 0:
        fails.append(
            f"MATH: {n_math} /Formula element(s), none with a MathML attachment "
            "(only TeX source). Screen readers fall back to raw glyphs, so "
            "\\vec reads as a bare letter. Check that the build ran enough "
            "passes for luamml to attach."
        )
    elif n_math and n_mathml < n_math:
        fails.append(f"MATH: {n_math - n_mathml} of {n_math} /Formula "
                     "element(s) lack a MathML attachment")

    prev = 0
    for lvl in i["headings"]:
        if prev and lvl > prev + 1:
            fails.append(f"HEADINGS: level jumps from H{prev} to H{lvl} "
                         "(WCAG 1.3.1/2.4.6)")
            break
        prev = lvl

    print(f"=== {path}")
    print(f"  tagged      : {'yes' if i['marked'] and i['structtree'] else 'NO'}")
    print(f"  /Lang       : {i['lang'] or '(unset)'}")
    print(f"  /Title      : {i['title'] or '(empty)'}")
    print(f"  figures     : {n_fig} tagged, {n_alt} with alt text"
          + (f" (source has {expect_figures})" if expect_figures is not None else ""))
    print(f"  formulas    : {n_math} tagged, {n_mathml} with MathML")
    print(f"  headings    : {len(i['headings'])} "
          f"(levels {sorted(set(i['headings'])) if i['headings'] else '-'})")
    top = ", ".join(f"{t.lstrip('/')}={n}" for t, n in i["tags"].most_common(8))
    print(f"  top tags    : {top}")

    if fails:
        print(f"  VERDICT     : FAIL ({len(fails)})")
        for f in fails:
            print(f"    - {f}")
    else:
        print("  VERDICT     : PASS")
    return 1 if fails else 0


def page_map(reader):
    return {pg.indirect_reference.idnum: n
            for n, pg in enumerate(reader.pages, 1)}


def collect_elements(path, want):
    """Yield (page, structure-element-dict) for every element of type `want`.

    Page numbers are inherited from the nearest ancestor that carries /Pg,
    because most elements do not carry one themselves.
    """
    r = pypdf.PdfReader(path)
    pages = page_map(r)
    root = r.trailer["/Root"]
    if "/StructTreeRoot" not in root:
        sys.exit(f"{path}: no structure tree — is this the tagged build?")
    out = []

    def pg_of(o):
        pg = o.get("/Pg")
        if pg is None:
            return None
        try:
            return pages.get(pg.indirect_reference.idnum)
        except AttributeError:
            return None

    def page_below(node, depth=0):
        """/Pg is usually carried by the leaves, not by the element itself, so
        an element's page has to be found by descending as well as inheriting."""
        if depth > 8:
            return None
        o = node.get_object()
        if isinstance(o, ArrayObject):
            for k in o:
                v = page_below(k, depth + 1)
                if v:
                    return v
            return None
        if not isinstance(o, DictionaryObject):
            return None
        v = pg_of(o)
        if v:
            return v
        k = o.get("/K")
        if k is not None and not isinstance(k, int):
            return page_below(k, depth + 1)
        return None

    def walk(node, lastpage):
        o = node.get_object()
        if isinstance(o, ArrayObject):
            for k in o:
                walk(k, lastpage)
            return
        if not isinstance(o, DictionaryObject):
            return
        lastpage = pg_of(o) or lastpage
        if str(o.get("/S")) == want:
            out.append((pg_of(o) or page_below(o) or lastpage, o))
        k = o.get("/K")
        if k is not None and not isinstance(k, int):
            walk(k, lastpage)

    walk(root["/StructTreeRoot"].get_object().get("/K"), None)
    return out


def dump_figures(path):
    """Print every tagged figure with its alt text, as a proofreading list."""
    figs = collect_elements(path, "/Figure")
    print(f"=== {path}")
    print(f"{len(figs)} tagged figure(s). Alt text below is what a screen reader "
          f"says INSTEAD of the picture.\n")
    for i, (pg, o) in enumerate(figs, 1):
        alt = o.get("/Alt")
        alt = str(alt).strip() if alt else None
        where = f"p.{pg}" if pg else "p.?"
        print(f"--- figure {i}  ({where})")
        if not alt:
            print("    *** NO ALT TEXT ***")
        else:
            for line in textwrap.wrap(alt, 76):
                print(f"    {line}")
        print()


def dump_math(path, contains=None):
    """Print every formula's TeX source and its MathML."""
    forms = collect_elements(path, "/Formula")
    print(f"=== {path}")
    print(f"{len(forms)} tagged formula(s).\n")
    shown = 0
    for i, (pg, o) in enumerate(forms, 1):
        tex, mathml = None, None
        for af in (o.get("/AF") or []):
            a = af.get_object()
            desc = str(a.get("/Desc") or "")
            try:
                data = a["/EF"]["/F"].get_data().decode("utf-8", errors="replace")
            except Exception:
                continue
            if "mathml" in desc.lower():
                mathml = data
            elif "tex" in desc.lower():
                tex = data
        if contains and not (tex and contains in tex):
            continue
        shown += 1
        where = f"p.{pg}" if pg else "p.?"
        print(f"--- formula {i}  ({where})")
        print(f"    TeX    : {(tex or '(none)').strip()[:300]}")
        if mathml:
            print(f"    MathML : {mathml.strip()[:400]}")
        else:
            print("    MathML : *** MISSING — this formula is not accessible ***")
        print()
    if contains:
        print(f"{shown} formula(s) matched {contains!r}.")


def dump_html(path, out_path, limit=None):
    """Write every formula's MathML into an HTML page.

    Why this exists
    ---------------
    When mathematics reads badly in a PDF there are three possible culprits and
    they need separating before anyone starts "fixing" things:

        1. the MathML in the document is wrong,
        2. the screen reader / math add-on cannot speak it,
        3. the PDF VIEWER never hands it to the screen reader.

    Browsers pass inline MathML straight to assistive technology, and that path
    is mature and well supported. So: open this file in a browser and listen. If
    the equations read correctly here but badly in the PDF, then the MathML and
    the add-on are both fine and the viewer is the broken link -- which is not
    something the LaTeX build can fix, and is worth knowing before spending a day
    on it.

    The output doubles as a rough accessible-HTML fallback for the mathematics.
    """
    forms = collect_elements(path, "/Formula")
    rows = []
    for i, (pg, o) in enumerate(forms, 1):
        tex, mathml = None, None
        for af in (o.get("/AF") or []):
            a = af.get_object()
            desc = str(a.get("/Desc") or "")
            try:
                data = a["/EF"]["/F"].get_data().decode("utf-8", errors="replace")
            except Exception:
                continue
            if "mathml" in desc.lower():
                mathml = data
            elif "tex" in desc.lower():
                tex = data
        if not mathml:
            continue
        rows.append((i, pg, tex, mathml))
        if limit and len(rows) >= limit:
            break

    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write("<!doctype html>\n<html lang='en-US'>\n<head>\n")
        fh.write("<meta charset='utf-8'>\n")
        fh.write(f"<title>Equations from {Path(path).name}</title>\n")
        fh.write("<style>body{font-family:system-ui,sans-serif;max-width:50em;"
                 "margin:2em auto;line-height:1.6} "
                 "li{margin:1.4em 0} code{color:#444;font-size:.85em} "
                 "math{font-size:1.2em}</style>\n</head>\n<body>\n")
        fh.write(f"<h1>Equations from {Path(path).name}</h1>\n")
        fh.write(f"<p>{len(rows)} equations, each as inline MathML. "
                 "Read this with your screen reader. If these speak correctly "
                 "but the PDF does not, the PDF viewer is the problem, not the "
                 "document.</p>\n<ol>\n")
        for i, pg, tex, mathml in rows:
            fh.write(f"<li><p>Formula {i}"
                     f"{f', page {pg}' if pg else ''}</p>\n")
            fh.write(f"{mathml}\n")
            if tex:
                esc = (tex.replace("&", "&amp;")
                          .replace("<", "&lt;").replace(">", "&gt;"))
                fh.write(f"<p><code>{esc.strip()}</code></p>\n")
            fh.write("</li>\n")
        fh.write("</ol>\n</body>\n</html>\n")

    print(f"wrote {out_path}  ({len(rows)} equations with MathML)")


def dump_tree(path, limit=400):
    reader = pypdf.PdfReader(str(path))
    root = reader.trailer["/Root"]
    if "/StructTreeRoot" not in root:
        sys.exit("no /StructTreeRoot")
    shown = [0]

    def visit(o, depth):
        if shown[0] >= limit:
            return
        s = o.get("/S")
        if not s:
            return
        extra = ""
        if o.get("/Alt"):
            extra = f'  alt="{str(o["/Alt"])[:60]}"'
        elif o.get("/AF"):
            descs = [str(a.get_object().get("/Desc")) for a in o["/AF"]]
            extra = f"  AF={descs}"
        print("  " * depth + str(s) + extra)
        shown[0] += 1

    walk(root["/StructTreeRoot"].get_object().get("/K"), visit)


def main():
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdfs", nargs="+")
    ap.add_argument("--expect-figures", type=int, default=None,
                    help="number of pictures the SOURCE contains; catches "
                         "figures silently demoted to artifacts")
    ap.add_argument("--tree", action="store_true",
                    help="dump the structure tree instead of auditing")
    ap.add_argument("--figures", action="store_true",
                    help="list every figure with its alt text, for proofreading")
    ap.add_argument("--math", action="store_true",
                    help="list every formula with its TeX source and MathML "
                         "(Acrobat cannot show you this)")
    ap.add_argument("--contains", metavar="TEX",
                    help="with --math, only formulas whose TeX contains this "
                         r"string, e.g. --contains '\vec'")
    ap.add_argument("--html", metavar="OUT.html",
                    help="write every formula's MathML to an HTML page, to test "
                         "whether the MathML or the PDF viewer is at fault")
    ap.add_argument("--limit", type=int, default=None,
                    help="with --html, stop after this many equations")
    a = ap.parse_args()

    # Same reason as pdf_text_audit.py: this prints Unicode math, and a cp1252
    # console would otherwise crash the report rather than show it.
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    except AttributeError:
        pass

    if a.tree:
        for p in a.pdfs:
            dump_tree(p)
        return 0

    if a.figures:
        for p in a.pdfs:
            dump_figures(p)
        return 0

    if a.math:
        for p in a.pdfs:
            dump_math(p, a.contains)
        return 0

    if a.html:
        for p in a.pdfs:
            dump_html(p, a.html, a.limit)
        return 0

    worst = 0
    for p in a.pdfs:
        worst = max(worst, audit(p, a.expect_figures))
        print()
    return worst


if __name__ == "__main__":
    sys.exit(main())
