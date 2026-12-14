# Tagging lessons: a course manual, then the first dissertation

What the accessibility work on a physics course manual (July to December
2026) and the first real dissertation case established about producing
WCAG 2.1 AA / PDF/UA-2 output from LaTeX, sorted by how far it can be trusted
for a dissertation. The code the course-manual lessons refer to is in
`latex-snippets.md` beside this file.

The course manual was ours to change: packages were removed, macros rewritten,
figures redrawn, math fonts replaced. A dissertation is not. Every lesson
below has to be re-read through that difference.

## Proven on the course manual (MiKTeX 26.5, LuaHBTeX 1.25.7, December 2026)

1. **The route.** The LaTeX Tagging Project: `\DocumentMetadata{...}` before
   `\documentclass`, engine lualatex. The line used in production:

       \DocumentMetadata{lang=en-US,pdfstandard=ua-2,pdfversion=2.0,tagging=on,tagging-setup={math/mathml/luamml=true}}\RequirePackage{lua-unicode-math}

2. **It can be injected on the command line, so the source is not edited:**

       lualatex -jobname=NAME -output-directory=BUILD "<the line above>\input{main.tex}"

   For a dissertation this is the preferred carrier: tagging becomes a
   `build-setting` ledger entry and the `.tex` files stay as approved.
3. **Three passes.** luamml writes MathML to a side file on one pass and
   attaches it on the next. One pass gives a tagged PDF with no accessible
   math, silently. A stale side file from an earlier build can hide that.
4. **A picture without `alt` disappears.** A `tikzpicture` with no `alt` is
   tagged as an artifact; an `\includegraphics` with no `alt` is announced by
   its file name. veraPDF passes both. Count pictures in the source and pass
   the number to `pdf_tag_audit.py --expect-figures`.
5. **`alt=` only exists when tagging is on.** In an untagged build the key is
   an error. If the student will ever compile the remediated source the old
   way, the preamble needs the no-op fallback (`latex-snippets.md`, snippet 1). That fallback is itself a ledger entry.
6. **`titlesec` is incompatible with heading tagging.** The tagging code
   replaces the kernel's sectioning; titlesec patches the same thing and dies
   at first use. On the course manual it was removed and the headings rebuilt, with a
   measured shift of up to 3 px. Thesis classes very often load titlesec. In
   a dissertation, removing it is a visible change: this is a likely
   LAYOUT-RISK decision for the faculty lead, not something to do quietly.
7. **Table header rows** are declared with
   `\tagpdfsetup{table/header-rows={1}}` before the table. Invisible.
8. **Title and language**: `pdftitle`, `pdflang`, `pdfdisplaydoctitle=true`.
   Invisible.
9. **Sectioning commands inside a list item break the structure** (every later
   item becomes a child). If a dissertation does this, the repair is
   structural markup, not rewording.
10. **`\[ ... \]` around a picture tags the picture as a formula.**
11. **A float started right after display math with no blank line** breaks
    tagpdf's paragraph hooks. The repair is a blank line in the source: check
    that it does not change the output before recording it as invisible.
12. **luamml defects with workarounds** (`latex-snippets.md`, snippets 2 and 3): decimals
    split as `0` `.` `50` in MathML; `\boxed` content reaching MathML as
    replacement characters. Both patches are load-time code, invisible on the
    page.
13. **Text-layer defects that `lua-unicode-math` cleared**: combining accents
    emitted before their base (`\vec`, `\hat`, `\neq`), and Private Use Area
    codepoints from extensible delimiters. One remains: a subscripted vector
    in display math still puts the arrow before its base.
14. **`siunitx` output reached the text layer mangled** on the course manual and was
    banned there. A dissertation will almost certainly use it and it cannot
    be removed. Measure what its output looks like in the tag tree and MathML
    with the current release before saying anything about it.
15. **Tools.** `pdftotext` cannot represent math alphanumerics; use pypdf.
    Never judge extracted text by eye in a terminal; compare codepoints.
16. **Version skew looks like a package conflict.** A tagged build that dies
    before `\begin{document}` on undefined kernel commands (for example
    `\DebugTemplatesOff`) means latex-lab is newer than the LaTeX format.
    Update the whole distribution before suspecting any package. On MiKTeX,
    `File 'pdfmanagement-init.sty' not found` means the package
    `pdfmanagement` is not installed.
17. **Failure signatures worth recognizing in a log or a validator report.**
    - `titlesec`: "Non standard sectioning command" warnings at load, then
      `Package titlesec Error: No format for this command.` at first use.
    - A sectioning command inside a list item: veraPDF reports an `LI` inside
      an `LI` (ISO 32005, Table 5). Changing the heading level does not help.
    - No MathML this pass: the log line
      `luamml will not create a MathML file`.
    - `\newline` straight after display math or the end of an environment:
      pdflatex tolerates it, tagged lualatex stops with
      `There's no line here to end.` Each one printed a blank line, so it
      cannot simply be deleted from a dissertation: the candidate invisible
      replacement is `\par\vspace{\baselineskip}`, to be measured.
18. **A picture inside `\[ ... \]` can stop the build, not only mis-tag.**
    Blank lines in the picture body become `\par` inside math. When it does
    build, the alt text never reaches a reader (lesson 10).
19. **Test the route on the whole document.** A part with no `\section`
    built tagged with `titlesec` loaded. A one-chapter trial would have
    certified a route that fails on the next chapter.
20. **After an engine change, read the log for silent losses:** `Missing
    character` (a glyph dropped with no error), hyperref's `Token not
    allowed` (bookmark text altered), duplicate destinations, undefined
    references. Confirm the page count: a truncated PDF can end cleanly.
21. **Math inside a figure's labels is not a formula in the tag tree.** It
    is reached only through the figure's alt text, so formula counts leave
    it out and the alt text has to carry it.
22. **Having no latex-lab module does not mean a package fails.**
    `tcolorbox` (including `breakable`) tagged cleanly as `Div` and passed
    PDF/UA-2. The same passing build loaded `enumitem`, `subcaption`,
    `wrapfig`, `float`, `longtable`, `fancyhdr`, `mathtools`, `bm`,
    `csquotes`, `pgfplots` and `circuitikz`; how heavily each was used was
    not recorded, so build and check before relying on any of them.
23. **Measured contrast of red link colours on white** (from 600 dpi
    pixels; 4.5:1 is the WCAG AA minimum): `red` 4.00:1 (fails),
    `red!95!black` 4.39 (fails), `red!90!black` 4.83, `red!85!black` 5.33.
    Any colour change in a dissertation is a style proposal for the faculty
    lead, not a fix to apply.

## Measured on the toy thesis in `tests/` (2026-12-11), and nothing larger

A four-page `report` with one PNG figure, one booktabs table, five formulas,
hyperref with coloured links, built by pdflatex as "approved":

| Build | Tagged | Alt | MathML | Words vs approved | Pages moved | Pixels differing per page |
|---|---|---|---|---|---|---|
| pdflatex, no metadata | no | | | identical | 0 | 0 |
| pdflatex + `\DocumentMetadata{...tagging=on}` | yes | yes | **none** | same letters, 6 spacing differences in the text layer | 0 | 0.06% to 0.55% |
| lualatex + metadata + luamml + `lua-unicode-math` | yes | yes | 5 of 5 | same letters, 1 math accent encoded differently | 0 | under 0.1% |
| lualatex + metadata, no `lua-unicode-math` | yes | yes | not checked | same letters | 0 | under 0.1% on one page |

So: on a trivial document, tagging by command-line injection worked on both
engines with the source untouched except the `alt=` key, and the page images
were close but **not identical**. What those small pixel differences are
(glyph positions, font substitution, link borders) was not investigated. On a
200-page dissertation "close" can become a moved page break, and a moved page
break changes the page numbers printed in the table of contents, which is
wording. The table columns in the tagged toy came through as `TD` only: no
header cells without explicit markup.

## Proven on the first real dissertation (December 2026)

One case: a physics dissertation of well over a hundred pages, class `report`
at 12pt, approved build pdflatex + bibtex, more than a thousand formulas, few
figures and tables, `titlesec`, `hyperref`, `mathtools`. Toolchain: MiKTeX 26.5,
LuaHBTeX 1.25.7, LaTeX 2026-06-01, latex-lab 2026, tagpdf 1.0c, luamml 0.9.2.
One case is one case: treat each point as a strong lead, not a guarantee.

1. **Zero layout change was reachable on lualatex with the approved fonts.**
   Result against the approved PDF: 0 real word differences, same page count,
   every glyph on every page within 0.017 pt of its approved position, no
   page raster above threshold, all links and bookmarks on the approved page.
   `lua-unicode-math` was not needed and was not used.
2. **It took a set of small compatibility files, not one line.** The tagged
   build is `lualatex "\input{a11y/tagging.tex}\input{thesis.tex}"`, and
   `a11y/tagging.tex` (new files, each a ledger entry, read only by the
   tagged build) holds `\DocumentMetadata` and loads the rest. What they had
   to put back, in the order the differences were found:
   - the approved fonts and input encoding (lualatex defaults to Latin Modern
     OpenType and drops some characters of an 8-bit source);
   - pdfTeX's hyphenation patterns and exceptions (otherwise line breaks move);
   - small kerning differences between the engines: italic correction after
     emphasized words before punctuation, spacing inside upright words in
     math, the skew of stacked math accents, a kern in the bibliography;
   - things the tagging code changes in the kernel: sorted citation ranges,
     footnote mark indent, indent after theorems, float placement, footnotes
     on a chapter's last page, the height of a footnote ending in a display;
   - page breaks and spacing around displayed equations;
   - link destinations: with tagging on, some contents entries and bookmarks
     pointed at the wrong page, and figure and table links landed above the
     caption, until the targets were re-created in the approved places.
3. **`titlesec` could stay.** Lesson 6 above still holds (it does break
   heading tagging out of the box), but a compatibility file that opens each
   heading's structure element itself kept the approved look and tagged the
   headings. Removing the package was not necessary.
4. **luamml's MathML needed many repairs for real physics notation.** Wrong
   or incomplete before the fixes: accents over letters, capital Greek,
   prescripts, negated relations, big delimiters, `\underbrace`, `\cancel`,
   `\boldsymbol`, the `gathered` environment of mathtools, ligatures in math
   text. All were fixed in load-time code with nothing printed changing. The
   fix file went through six versions, one or two per chapter: expect to
   audit the MathML of every chapter (`pdf_tag_audit.py --math` / `--html`),
   not only the first.
5. **Five lualatex passes** (with bibtex after the first and second) when the
   lists of figures and tables contain citations: bibtex must run twice and
   luamml attaches on the pass after it writes.
6. **Reproduce the approved PDF before anything else, down to the font
   files.** The first untouched build had Type 3 bitmap fonts where the
   approved PDF had Type 1 outlines, because two font packages were not
   installed (`cm-super`, `bbold-type1`). Bitmap fonts have no Unicode map.
   Check the font list of both PDFs (`pdffonts`) at the baseline step.
7. **The approved source and the approved PDF can disagree.** Here by one
   space on one line. Word comparison called it a word-boundary difference;
   only a glyph-position comparison showed 70 glyphs displaced on that line.
   This is why `fidelity_check.py` now compares glyph by glyph. What to do
   about such a difference is the faculty lead's decision, and a visible
   ledger entry.
8. **Word comparison alone gives false alarms on a tagged lualatex build.**
   The two engines write text operators differently, mostly inside math, so
   extraction order differs on pages where every glyph is identical. The
   check reports these as extraction-order-only and does not fail on them. A
   tagged build also adds real space characters with no ink; the check
   counts and forgives them.
9. **veraPDF can fail on a fault that is already in the approved PDF.** One
   failed check in all three profiles (PDF/UA-2, WTPDF accessibility and
   reuse), clause 8.4.5.6: a font size with no font file of its own borrowed
   another size's file, so the widths in the font program did not match the
   widths the PDF declared. Fix: a text-form (PFA) copy of the font with the
   affected widths corrected and outlines untouched, and a map line in the
   tagged build only. The ledger carries text, so a binary font file cannot
   be an entry; the PFA form can. Check the font's license before shipping a
   modified copy.
10. **A wrong note costs an id.** Reverting and re-applying an entry only to
    reword its note for the student changes its id and every reference to
    it. Use `ledger.py amend` for notes. Ids of reverted entries are never
    reused.
11. **If the engine changed, the student needs build instructions.** They
    may edit what we added and rebuild. Write `cases/<case>/CHANGES-NOTE.md`
    (requirements, the exact commands, what to expect); `ledger.py render`
    puts it at the top of `CHANGES.md`. Run those commands as written in a
    fresh unzip of the source archive before handing them over.
12. **The compatibility files depend on the release.** Several patch
    internals of one LaTeX, latex-lab, titlesec and luamml release. After
    any TeX update, rebuild and repeat the full comparison.

## Still not known

- Whether the student's thesis class and package set tag at all. Check each
  package against https://latex3.github.io/tagging-project/tagging-status/
  and by building. Likely trouble: `titlesec`, `tocloft`, `fancyhdr` content,
  `subcaption`/`subfig`, `longtable`/`ltxtable`, `pdfpages` (inserted
  published papers arrive as untagged pages), `minted`/`listings`,
  `algorithm2e`, `glossaries`, `natbib`/`biblatex` back-references,
  `siunitx`, `physics`, `feynmp`/`tikz-feynman`, two-sided layouts with
  `setspace`.
- Whether zero layout change is reachable for a document with a custom
  thesis class, `\include`d chapters, many floats, or a package from the
  list above that the first case did not use. It was reachable once, for a
  `report`-class document (see the section above).
- Whether the approved PDF can be reproduced from the approved source on the
  machine at hand. If the untouched build already differs from the student's
  PDF (different TeX release), every later comparison needs both baselines.
- What PAC and Acrobat's accessibility checker say. veraPDF was run on the
  first case; the other two were not.
- How any of it sounds. No screen reader has been run on the output, and
  viewer support for the MathML and for PDF 2.0 structure destinations was
  not tested.
- Whether the same files work on TeX Live. Only MiKTeX was used.
