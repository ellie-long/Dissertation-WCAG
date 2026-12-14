#!/usr/bin/env python3
"""fidelity_check.py: is the remediated PDF the same document as the approved one?

    python tools/fidelity_check.py APPROVED.pdf CANDIDATE.pdf [--raster] [--dpi 60]
                                   [--pages 12-40] [--glyph-tol 0.05] [--out report.md]

The committee approved the wording and the figures. This compares the two PDFs
on exactly those, and reports layout separately:

  WORDS    the full word sequence of each document (pypdf text layer, compared
           after Unicode NFKC folding so that a math-font change does not read
           as a wording change). GATING: any real difference fails.
  GLYPHS   every glyph shown on every page, read from the page content
           itself (which font, which character code, what size, where), not
           from the text layer. GATING on the glyphs: both documents must show
           the same glyphs the same number of times. The only glyphs forgiven
           are white-space glyphs from a font the approved PDF does not use
           (a tagged build adds real space characters; they have no ink).
           REPORTED on position: pages where a glyph sits more than
           --glyph-tol points from its approved place.
           This is what makes the comparison independent of the TeX engine.
           pdfTeX and LuaTeX write the same page with different text
           operators, and a text-layer reader then infers different spaces and
           a different reading order inside math. So a WORDS difference that
           lies wholly on pages where every glyph is the same glyph at the
           same position, and where the text layer holds the same characters,
           is counted as "extraction-order only" and does not fail.
  IMAGES   every embedded raster image, by size and a hash of its decoded
           pixels, as a multiset. GATING. Vector figures (TikZ, included PDF or
           EPS) are not images in this sense; they are covered by --raster and
           by the fidelity-verifier's eyes.
  PAGES    page count, and for each page whether its words are the same.
           REPORTED, not gating: a page-break shift is a layout side effect
           that must be listed in the change record, not a wording change.
  RASTER   (--raster) each page of both PDFs is rendered and compared pixel by
           pixel. Only meaningful when the page counts agree. Pages above the
           threshold are listed for a person or the verifier agent to look at.

A text layer is not ground truth for math: two engines can emit the same
equation's glyphs in a different order. A difference in letters or digits
always fails. A difference only in accents, operators or other symbols is listed
under "look" and does not fail by itself: the verifier decides by looking at
the two pages, and a real one is a finding.

Exit code 1 if WORDS, GLYPHS or IMAGES fail.
"""
import argparse
import difflib
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

try:
    import pypdf
    from pypdf.generic import ContentStream
except ImportError:
    sys.exit("fidelity_check: needs pypdf (pip install pypdf)")


def shown(p):
    """A path as written into a report: from the project folder down, never the
    machine's full path (reports go to the student)."""
    root = Path(__file__).resolve().parent.parent
    try:
        return (Path(root.name) / Path(p).resolve().relative_to(root)).as_posix()
    except ValueError:
        return Path(p).name


def find_pdftoppm():
    cand = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/MiKTeX/miktex/bin/x64/pdftoppm.exe"
    return str(cand) if cand.exists() else shutil.which("pdftoppm")


def page_range(spec, n):
    if not spec:
        return list(range(n))
    a, _, b = spec.partition("-")
    lo, hi = int(a), int(b or a)
    return [i for i in range(n) if lo <= i + 1 <= hi]


def normalise(text):
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("­", "")                    # soft hyphen
    text = re.sub(r"[‐‑−]", "-", text)     # hyphen variants, minus
    text = re.sub(r"-\s*\n\s*", "", text)                # line-end hyphenation
    return text


def page_words(reader, indices):
    out = []
    for i in indices:
        try:
            t = reader.pages[i].extract_text() or ""
        except Exception as e:  # a page pypdf cannot read is itself a finding
            t = f"[[pypdf could not read page {i + 1}: {e}]]"
        out.append(normalise(t).split())
    return out


def dehyphen(w):
    return w.replace("-", "")


def bare(w):
    """Letters and digits only: drops accents, modifier glyphs and punctuation-like marks."""
    return "".join(c for c in unicodedata.normalize("NFKD", w)
                   if unicodedata.category(c)[0] in "LN" and unicodedata.category(c) != "Lm")


def word_diffs(a, b, limit):
    """Return (real, boundary_only, accent_only): lists of (tag, a_words, b_words, a_index).

    `limit` is kept for callers; all differences are returned and the caller cuts the printout."""
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    real, hyph, accent = [], [], []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        left, right = a[i1:i2], b[j1:j2]
        item = (tag, left, right, i1)
        if dehyphen("".join(left)) == dehyphen("".join(right)):
            hyph.append(item)
        elif bare("".join(left)) == bare("".join(right)) and bare("".join(left)):
            accent.append(item)
        else:
            real.append(item)
    return real, hyph, accent


def image_inventory(reader, indices):
    seen, inv = set(), Counter()

    def walk(resources):
        try:
            xobjs = resources.get("/XObject")
        except Exception:
            return
        if xobjs is None:
            return
        xobjs = xobjs.get_object()
        for name in xobjs:
            ref = xobjs.raw_get(name)
            key = getattr(ref, "idnum", None)
            obj = xobjs[name]
            sub = obj.get("/Subtype")
            if sub == "/Image":
                try:
                    data = obj.get_data()
                except Exception:
                    data = getattr(obj, "_data", b"") or b""
                inv[(int(obj.get("/Width", 0)), int(obj.get("/Height", 0)),
                     hashlib.sha256(data).hexdigest()[:20])] += 1
            elif sub == "/Form":
                if key is not None:
                    if key in seen:
                        continue
                    seen.add(key)
                if "/Resources" in obj:
                    walk(obj["/Resources"])

    for i in indices:
        page = reader.pages[i]
        if "/Resources" in page:
            walk(page["/Resources"])
    return inv


def mat_mul(m, n):
    """PDF matrices as 6-tuples, row-vector convention: point * m * n."""
    a, b, c, d, e, f = m
    A, B, C, D, E, F = n
    return (a * A + b * C, a * B + b * D, c * A + d * C, c * B + d * D,
            e * A + f * C + E, e * B + f * D + F)


IDENT = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


class FontInfo:
    """What the glyph walk needs from one font: its name without the subset
    prefix, its advance widths, and which codes its ToUnicode map calls white space."""

    def __init__(self, fobj):
        fobj = fobj.get_object()
        name = str(fobj.get("/BaseFont", fobj.get("/Name", "?"))).lstrip("/")
        self.name = re.sub(r"^[A-Z]{6}\+", "", name)
        self.subtype = str(fobj.get("/Subtype", ""))
        self.two_byte = self.subtype == "/Type0"
        self.scale = 0.001
        self.widths = {}
        self.default = 0.0
        if self.two_byte:
            d = fobj["/DescendantFonts"][0].get_object()
            self.default = float(d.get("/DW", 1000))
            w = d.get("/W")
            if w is not None:
                w = [x.get_object() if hasattr(x, "get_object") else x for x in w.get_object()]
                i = 0
                while i + 1 < len(w):
                    first = int(w[i])
                    if isinstance(w[i + 1], list):
                        for k, v in enumerate(w[i + 1]):
                            self.widths[first + k] = float(v)
                        i += 2
                    else:
                        for code in range(first, int(w[i + 1]) + 1):
                            self.widths[code] = float(w[i + 2])
                        i += 3
        else:
            first = int(fobj.get("/FirstChar", 0))
            ws = fobj.get("/Widths")
            if ws is not None:
                for k, v in enumerate(ws.get_object()):
                    self.widths[first + k] = float(v.get_object() if hasattr(v, "get_object") else v)
            fd = fobj.get("/FontDescriptor")
            if fd is not None:
                self.default = float(fd.get_object().get("/MissingWidth", 0))
            if self.subtype == "/Type3":
                fm = fobj.get("/FontMatrix")
                if fm is not None:
                    self.scale = float(fm[0])
        self.tounicode = None
        tu = fobj.get("/ToUnicode")
        if tu is not None:
            try:
                self.tounicode = tu.get_object().get_data().decode("latin-1")
            except Exception:
                self.tounicode = None
        self._space = {}

    def width(self, code):
        return self.widths.get(code, self.default) * self.scale

    def is_space(self, code):
        """True only if this font's ToUnicode map sends the code to white space."""
        if code in self._space:
            return self._space[code]
        res = False
        if self.tounicode:
            for blk in re.findall(r"beginbfchar(.*?)endbfchar", self.tounicode, re.S):
                for src, dst in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]*)>", blk):
                    if int(src, 16) == code:
                        try:
                            s = bytes.fromhex(dst).decode("utf-16-be")
                            res = s != "" and s.strip() == ""
                        except Exception:
                            res = False
            for blk in re.findall(r"beginbfrange(.*?)endbfrange", self.tounicode, re.S):
                for lo, hi, dst in re.findall(
                        r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", blk):
                    if int(lo, 16) <= code <= int(hi, 16):
                        try:
                            res = chr(int(dst, 16) + code - int(lo, 16)).strip() == ""
                        except Exception:
                            res = False
        self._space[code] = res
        return res


def page_glyphs(page, reader):
    """Every glyph the page shows, as (font name, code, size, x, y, is_space).

    Walks the content stream (and any form XObjects) keeping the text state, so
    the result does not depend on how the engine grouped glyphs into strings."""
    out = []
    font_cache = {}

    def run(content, resources, ctm, depth):
        try:
            fres = resources.get("/Font")
            fres = fres.get_object() if fres is not None else {}
        except Exception:
            fres = {}
        try:
            xobjs = resources.get("/XObject")
            xobjs = xobjs.get_object() if xobjs is not None else None
        except Exception:
            xobjs = None
        local = {}

        def font(name):
            if name not in local:
                ref = fres.raw_get(name) if hasattr(fres, "raw_get") else None
                key = getattr(ref, "idnum", None)
                if key is not None and key in font_cache:
                    local[name] = font_cache[key]
                else:
                    local[name] = FontInfo(fres[name])
                    if key is not None:
                        font_cache[key] = local[name]
            return local[name]

        stack = []
        tm = tlm = IDENT
        tc = tw = ts = tl = 0.0
        th = 1.0
        fnt, fs = None, 0.0

        def show(data):
            nonlocal tm
            if fnt is None:
                return
            if hasattr(data, "original_bytes"):
                data = data.original_bytes
            elif isinstance(data, str):
                data = data.encode("latin-1", "replace")
            step = 2 if fnt.two_byte else 1
            for i in range(0, len(data) - step + 1, step):
                code = int.from_bytes(data[i:i + step], "big")
                m = mat_mul((1, 0, 0, 1, 0, ts), mat_mul(tm, ctm))
                size = fs * (m[0] ** 2 + m[1] ** 2) ** 0.5
                out.append((fnt.name, code, round(size, 2), m[4], m[5], fnt.is_space(code)))
                tx = (fnt.width(code) * fs + tc + (tw if (step == 1 and code == 32) else 0.0)) * th
                tm = mat_mul((1, 0, 0, 1, tx, 0), tm)

        for operands, op in ContentStream(content, reader).operations:
            if op == b"q":
                stack.append((ctm, tc, tw, th, tl, ts, fnt, fs))
            elif op == b"Q":
                if stack:
                    ctm, tc, tw, th, tl, ts, fnt, fs = stack.pop()
            elif op == b"cm":
                ctm = mat_mul(tuple(float(x) for x in operands), ctm)
            elif op == b"BT":
                tm = tlm = IDENT
            elif op == b"Tf":
                fnt, fs = font(operands[0]), float(operands[1])
            elif op == b"Tc":
                tc = float(operands[0])
            elif op == b"Tw":
                tw = float(operands[0])
            elif op == b"Tz":
                th = float(operands[0]) / 100.0
            elif op == b"TL":
                tl = float(operands[0])
            elif op == b"Ts":
                ts = float(operands[0])
            elif op in (b"Td", b"TD"):
                tx, ty = float(operands[0]), float(operands[1])
                if op == b"TD":
                    tl = -ty
                tlm = mat_mul((1, 0, 0, 1, tx, ty), tlm)
                tm = tlm
            elif op == b"Tm":
                tm = tlm = tuple(float(x) for x in operands)
            elif op == b"T*":
                tlm = mat_mul((1, 0, 0, 1, 0, -tl), tlm)
                tm = tlm
            elif op == b"Tj":
                show(operands[0])
            elif op in (b"'", b'"'):
                if op == b'"':
                    tw, tc = float(operands[0]), float(operands[1])
                tlm = mat_mul((1, 0, 0, 1, 0, -tl), tlm)
                tm = tlm
                show(operands[-1])
            elif op == b"TJ":
                for item in operands[0]:
                    if isinstance(item, (int, float)):
                        tm = mat_mul((1, 0, 0, 1, -float(item) / 1000.0 * fs * th, 0), tm)
                    else:
                        show(item)
            elif op == b"Do" and xobjs is not None and depth < 6:
                try:
                    xo = xobjs[operands[0]]
                except Exception:
                    continue
                if xo.get("/Subtype") == "/Form":
                    m = xo.get("/Matrix")
                    sub = mat_mul(tuple(float(x) for x in m), ctm) if m is not None else ctm
                    res = xo.get("/Resources")
                    run(xo, res.get_object() if res is not None else resources, sub, depth + 1)

    res = page.get("/Resources")
    contents = page.get_contents()
    if contents is not None:
        run(contents, res.get_object() if res is not None else {}, IDENT, 0)
    return out


def glyph_page_positions(ga, gb, tol):
    """Pair the glyphs of two pages by (font, code, size) and nearest position.
    Return (ok, worst shift in points, note)."""
    A, B = defaultdict(list), defaultdict(list)
    for g in ga:
        A[g[:3]].append((g[3], g[4]))
    for g in gb:
        B[g[:3]].append((g[3], g[4]))
    counts_a = Counter({k: len(v) for k, v in A.items()})
    counts_b = Counter({k: len(v) for k, v in B.items()})
    missing, added = sum((counts_a - counts_b).values()), sum((counts_b - counts_a).values())
    worst, moved = 0.0, 0
    for k in A:
        if len(A[k]) != len(B.get(k, ())):
            continue
        la, lb = sorted(A[k]), sorted(B[k])
        direct = [max(abs(p[0] - q[0]), abs(p[1] - q[1])) for p, q in zip(la, lb)]
        if max(direct) <= tol:
            worst = max(worst, max(direct))
            continue
        rest = list(lb)
        for p in la:  # same glyphs can sort differently when one moved: pair by nearest
            j = min(range(len(rest)), key=lambda i: max(abs(rest[i][0] - p[0]), abs(rest[i][1] - p[1])))
            q = rest.pop(j)
            d = max(abs(p[0] - q[0]), abs(p[1] - q[1]))
            worst = max(worst, d)
            if d > tol:
                moved += 1
    ok = not missing and not added and moved == 0
    parts = []
    if moved:
        parts.append(f"{moved} of {len(ga)} glyphs moved, largest shift {worst:.2f} pt")
    if missing or added:
        parts.append(f"{missing} glyphs only in approved, {added} only in candidate on this page")
    return ok, worst, "; ".join(parts)


def glyph_compare(ra, rb, ia, ib, tol):
    """Engine-independent comparison of what is shown. See the module docstring."""
    errors = []

    def collect(reader, indices, label):
        pages = []
        for i in indices:
            try:
                pages.append(page_glyphs(reader.pages[i], reader))
            except Exception as e:
                errors.append(f"{label} page {i + 1}: glyphs could not be read ({e})")
                pages.append(None)
        return pages

    GA, GB = collect(ra, ia, "approved"), collect(rb, ib, "candidate")
    fonts_a = {g[0] for p in GA if p for g in p}
    extra_spaces = 0
    kept_b = []
    for p in GB:
        if p is None:
            kept_b.append(None)
            continue
        keep = []
        for g in p:
            if g[5] and g[0] not in fonts_a:
                extra_spaces += 1
            else:
                keep.append(g)
        kept_b.append(keep)
    fonts_b = {g[0] for p in kept_b if p for g in p}
    ca = Counter(g[:3] for p in GA if p for g in p)
    cb = Counter(g[:3] for p in kept_b if p for g in p)
    only_a, only_b = ca - cb, cb - ca
    res = dict(n_a=sum(len(p) for p in GA if p), n_b=sum(len(p) for p in GB if p),
               extra_spaces=extra_spaces, only_a=only_a, only_b=only_b,
               fonts_only_a=sorted(fonts_a - fonts_b), fonts_only_b=sorted(fonts_b - fonts_a),
               set_ok=not only_a and not only_b and not errors, errors=errors,
               paired=len(ia) == len(ib), page_ok=[], bad_pages=[], worst=0.0)
    if res["paired"]:
        for k in range(len(ia)):
            if GA[k] is None or kept_b[k] is None:
                res["page_ok"].append(False)
                res["bad_pages"].append((ia[k] + 1, "glyphs could not be read"))
                continue
            ok, worst, note = glyph_page_positions(GA[k], kept_b[k], tol)
            res["page_ok"].append(ok)
            res["worst"] = max(res["worst"], worst)
            if not ok:
                res["bad_pages"].append((ia[k] + 1, note))
    return res


def raster_compare(pdf_a, pdf_b, dpi, first, last):
    exe = find_pdftoppm()
    if not exe:
        return None, "pdftoppm not found; raster comparison skipped"
    try:
        from PIL import Image, ImageChops, ImageFilter
    except ImportError:
        return None, "Pillow not installed; raster comparison skipped"
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        for tag, pdf in (("a", pdf_a), ("b", pdf_b)):
            subprocess.run([exe, "-r", str(dpi), "-gray", "-png", "-f", str(first), "-l", str(last),
                            str(pdf), str(Path(tmp) / tag)], check=True)
        fa = sorted(Path(tmp).glob("a-*.png"))
        fb = sorted(Path(tmp).glob("b-*.png"))
        for pa, pb in zip(fa, fb):
            ia, ib = Image.open(pa).convert("L"), Image.open(pb).convert("L")
            page = int(pa.stem.split("-")[-1])
            if ia.size != ib.size:
                rows.append((page, 1.0, "page size differs"))
                continue
            # A slight blur forgives sub-pixel anti-aliasing and nothing larger.
            d = ImageChops.difference(ia.filter(ImageFilter.GaussianBlur(1)),
                                      ib.filter(ImageFilter.GaussianBlur(1)))
            hist = d.histogram()
            changed = sum(hist[40:]) / (ia.size[0] * ia.size[1])
            rows.append((page, changed, ""))
    return rows, ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("approved", type=Path)
    ap.add_argument("candidate", type=Path)
    ap.add_argument("--pages", default="", help="page range in BOTH files, e.g. 12-40 (same pagination assumed)")
    ap.add_argument("--raster", action="store_true")
    ap.add_argument("--dpi", type=int, default=60)
    ap.add_argument("--raster-threshold", type=float, default=0.0005,
                    help="fraction of pixels that may differ before a page is listed")
    ap.add_argument("--limit", type=int, default=60, help="most word differences to print")
    ap.add_argument("--glyph-tol", type=float, default=0.05,
                    help="points a glyph may sit from its approved position before its page is listed")
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args()

    ra, rb = pypdf.PdfReader(str(a.approved)), pypdf.PdfReader(str(a.candidate))
    na, nb = len(ra.pages), len(rb.pages)
    ia, ib = page_range(a.pages, na), page_range(a.pages, nb)

    L = [f"# Fidelity check", "", f"- approved : `{shown(a.approved)}` ({na} pages)",
         f"- candidate: `{shown(a.candidate)}` ({nb} pages)"]
    if a.pages:
        L.append(f"- pages compared: {a.pages}")
    L.append("")

    pa, pb = page_words(ra, ia), page_words(rb, ib)
    wa = [w for p in pa for w in p]
    wb = [w for p in pb for w in p]
    if wa == wb:
        real, hyph, accent = [], [], []
    else:
        real, hyph, accent = word_diffs(wa, wb, a.limit)

    G = glyph_compare(ra, rb, ia, ib, a.glyph_tol)
    # A page is "clean" when every glyph is the same glyph at the same position and
    # the text layer holds the same characters. Only then can a word difference on
    # it be an artefact of how the text layer was read.
    clean = []
    if G["paired"]:
        clean = [G["page_ok"][k] and Counter("".join(pa[k])) == Counter("".join(pb[k]))
                 for k in range(len(ia))]
    starts, run = [], 0
    for p in pa:
        starts.append(run)
        run += len(p)

    def page_index(idx):
        k = 0
        for j, s in enumerate(starts):
            if s <= idx:
                k = j
        return k

    order_only = []
    if clean and real:
        keep = []
        for item in real:
            _, left, _, i1 = item
            lo, hi = max(0, i1 - 1), min(max(len(wa) - 1, 0), i1 + len(left))
            pages = {page_index(i) for i in range(lo, hi + 1)}
            (order_only if all(clean[k] for k in pages) else keep).append(item)
        real = keep
    words_ok = not real
    L += ["## WORDS (gating)", "", f"- approved: {len(wa)} words; candidate: {len(wb)} words",
          f"- real differences: {len(real)}{' (printout cut at --limit)' if len(real) > a.limit else ''}",
          f"- extraction-order-only differences (on pages where every glyph and its position are identical "
          f"and the text layer has the same characters): {len(order_only)}",
          f"- word-boundary-only differences (same characters; a space or line-end hyphen moved): {len(hyph)}",
          f"- accent-or-symbol-only differences (same letters and digits; LOOK at each, usually math accents): {len(accent)}",
          f"- VERDICT: {'PASS' if words_ok else 'FAIL'}", ""]
    if len(wa) < 50 * max(1, len(ia)):
        L += ["- WARNING: very few words extracted from the approved PDF. If it is a scan or has a",
              "  broken text layer, this check proves nothing; say so in the report.", ""]

    def loc(idx):
        run = 0
        for k, p in enumerate(pa):
            run += len(p)
            if idx < run:
                return ia[k] + 1
        return ia[-1] + 1 if ia else 0

    for tag, left, right, i1 in real[:a.limit]:
        ctx = " ".join(wa[max(0, i1 - 6):i1])
        L += [f"- approved p.{loc(i1)}, after \"...{ctx}\": {tag}",
              f"    - approved : `{' '.join(left)[:300]}`",
              f"    - candidate: `{' '.join(right)[:300]}`"]
    if real:
        L.append("")
    for tag, left, right, i1 in accent[:40]:
        L += [f"- look: approved p.{loc(i1)}: `{' '.join(left)[:120]}` vs `{' '.join(right)[:120]}`"]
    if accent:
        L.append("")
    if order_only:
        pages = sorted({loc(i1) for _, _, _, i1 in order_only})
        L += [f"- extraction-order-only differences are on approved pages: {pages[:120]}", ""]

    glyphs_ok = G["set_ok"]
    L += ["## GLYPHS (gating on the glyphs shown; positions reported)", "",
          f"- approved: {G['n_a']} glyphs; candidate: {G['n_b']} glyphs, of which {G['extra_spaces']} are "
          f"white-space glyphs from a font the approved PDF does not use (forgiven, no ink)",
          f"- fonts only in approved: {G['fonts_only_a'] or 'none'}; only in candidate: {G['fonts_only_b'] or 'none'}",
          f"- glyphs shown in one document and not the other: {sum(G['only_a'].values())} only in approved, "
          f"{sum(G['only_b'].values())} only in candidate",
          f"- VERDICT: {'PASS' if glyphs_ok else 'FAIL'}"]
    for name, extra in (("only in approved", G["only_a"]), ("only in candidate", G["only_b"])):
        for (font, code, size), n in sorted(extra.items())[:40]:
            L.append(f"    - {name}: font {font}, code {code}, size {size}, count {n}")
    if G["paired"]:
        bad = G["bad_pages"]
        L += [f"- positions (tolerance {a.glyph_tol} pt): {len(ia) - len(bad)} of {len(ia)} pages have every glyph "
              f"at its approved position; largest shift anywhere {G['worst']:.3f} pt"]
        for page, note in bad[:200]:
            L.append(f"    - p.{page}: {note}")
    else:
        L.append("- positions: not compared, page counts differ so pages cannot be paired")
    for note in G["errors"][:20]:
        L.append(f"- WARNING: {note}")
    L.append("")

    inv_a, inv_b = image_inventory(ra, ia), image_inventory(rb, ib)
    only_a, only_b = inv_a - inv_b, inv_b - inv_a
    images_ok = not only_a and not only_b
    L += ["## IMAGES (gating)", "",
          f"- approved: {sum(inv_a.values())} embedded raster images; candidate: {sum(inv_b.values())}",
          f"- VERDICT: {'PASS' if images_ok else 'FAIL'}", ""]
    for name, extra in (("only in approved", only_a), ("only in candidate", only_b)):
        for (w, h, digest), n in sorted(extra.items()):
            L.append(f"- {name}: {w}x{h} px, hash {digest}, count {n}")
    if not images_ok:
        L += ["", "An image that was re-encoded by a different engine can hash differently while",
              "looking identical (PNG alpha split, colour-space conversion). Compare the listed",
              "images by eye and with --raster before calling this a real change.", ""]

    L += ["## PAGES (reported, not gating)", ""]
    if len(ia) != len(ib):
        L += [f"- page count differs: {len(ia)} vs {len(ib)}. This is a layout side effect and must",
              "  appear in the change record with the cause.", ""]
    else:
        moved = [ia[k] + 1 for k in range(len(ia)) if pa[k] != pb[k]]
        L += [f"- page count equal ({len(ia)})",
              f"- pages whose words differ: {len(moved)}" + (f" -> {moved[:80]}" if moved else ""), ""]

    if a.raster:
        L += ["## RASTER (reported)", ""]
        if len(ia) != len(ib):
            L += ["- skipped: page counts differ, so pages cannot be paired", ""]
        else:
            rows, msg = raster_compare(a.approved, a.candidate, a.dpi, ia[0] + 1, ia[-1] + 1)
            if rows is None:
                L += [f"- {msg}", ""]
            else:
                over = [(p, c, n) for p, c, n in rows if c > a.raster_threshold or n]
                L += [f"- {len(rows)} pages rendered at {a.dpi} dpi; {len(over)} above threshold "
                      f"({a.raster_threshold:.4%} of pixels)"]
                for p, c, n in over[:200]:
                    L.append(f"    - p.{p}: {c:.3%} of pixels differ {n}")
                L.append("")

    overall = words_ok and glyphs_ok and images_ok
    L += ["## Overall", "", f"VERDICT : {'PASS' if overall else 'FAIL'} "
          f"(words {'ok' if words_ok else 'FAIL'}, glyphs {'ok' if glyphs_ok else 'FAIL'}, "
          f"images {'ok' if images_ok else 'FAIL'})"]
    report = "\n".join(L) + "\n"
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(report, encoding="utf-8")
        print(f"wrote {a.out}")
        print(L[-1])
    else:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        print(report)
    sys.exit(0 if overall else 1)


if __name__ == "__main__":
    main()
