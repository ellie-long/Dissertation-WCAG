# WCAG 2.1 Level AA, mapped to a LaTeX dissertation PDF

The working checklist for this project. WCAG 2.1 AA is 50 success criteria
(30 Level A, 20 Level AA). Most are about web pages that move, play media or
take input; a dissertation PDF is a static document, so many are not
applicable. Every one is listed anyway, so that "not applicable" is a decision
someone can check and not an omission.

The legal frame (ADA Title II, 28 CFR Part 35 subpart H, the DOJ rule that
adopts WCAG 2.1 AA) is in `ada-title-ii-web-rule.pdf` / `.txt` beside this
file. It is 289 pages; never read it through. Grep the `.txt` (form-feed page
breaks, same pagination as the PDF) for a section number or phrase and read
only that region. The codified rule text is pages 50 to 56 only: definitions
50 to 52 ("conventional electronic documents", 51), section 35.200 on 53,
35.201 exceptions on 54, 35.202 conforming alternate versions on 55, 35.203
on 55 to 56, 35.204 and 35.205 on 56. The rest is the Department's
section-by-section guidance (conventional electronic documents 156 to 170,
course content 190 to 228, conforming alternate versions 232 to 239,
fundamental alteration and undue burden 242 to 251). Whether and how the
rule reaches a particular dissertation (deposit date, the archive, the
repository's own requirements) is an institutional question. Agents here report
against WCAG 2.1 AA and do not make legal determinations.

## The starting assumption

The student learned that WCAG exists about twenty minutes ago. Assume nothing
was built in: an untagged PDF from pdflatex, no title or language in the
metadata, no alt text anywhere, tables as bare `tabular`, math as glyphs,
hyperref link colours at whatever the template chose, figures made with
whatever colours the plotting library defaulted to. Confirm each by
measurement; do not assume the opposite either.

## The fix classes

Each failing criterion ends up in exactly one class. The class decides what
this project is allowed to do.

| Class | Meaning | What happens |
|---|---|---|
| **INVISIBLE** | Fixed by structure, metadata or markup that changes nothing a sighted reader can see | Applied through the ledger |
| **NEW-TEXT** | Fixed by adding words the committee never saw, that do not print (alt text, table summaries, link descriptions, MathML) | Written as if final, applied through the ledger, every one listed for the student to approve |
| **LAYOUT-RISK** | The fix itself is invisible, but the build change that carries it can move a line or page break | Applied only if the fidelity check shows no change, or the faculty lead approves the measured change |
| **STYLE** | Fixed only by a visible change that is not wording or a figure (a link colour, a rule weight) | NOT applied. Listed as a proposal with the exact patch |
| **CONTENT** | Fixed only by changing approved wording or an approved figure | NEVER applied. Reported in CONTENT-LEVEL-ISSUES.md |

## Level A

| SC | Name | Applies? | What it means here | How to test | Usual fix | Class |
|---|---|---|---|---|---|---|
| 1.1.1 | Non-text Content | **Yes, the largest item** | Every figure, plot, diagram, photo, scanned page and logo has a text alternative; pure decoration is marked as an artifact | `figure_inventory.py` count vs `pdf_tag_audit.py --expect-figures`; read every alt text against its figure | `alt={...}` on each `\includegraphics` / `tikzpicture`; long descriptions where a short alt cannot carry the content | NEW-TEXT |
| 1.2.1 | Audio-only / Video-only (prerecorded) | No, unless media is embedded | | Check for embedded media | | |
| 1.2.2 | Captions (prerecorded) | No, unless media is embedded | | | | |
| 1.2.3 | Audio Description or Media Alternative | No, unless media is embedded | | | | |
| 1.3.1 | Info and Relationships | **Yes** | Headings are tagged as headings at the right level; lists as lists; tables as tables with header cells; captions tied to their figure; footnotes, TOC, bibliography, equations as structure | `pdf_tag_audit.py`, `--tree`; table TH count; veraPDF | Tagged build (`\DocumentMetadata`), table header markup, replace hand-made "headings" (bold text) only by tagging them, never by rewording | INVISIBLE / LAYOUT-RISK |
| 1.3.2 | Meaningful Sequence | **Yes** | The tag order reads in the order a person would: floats, footnotes, margin notes, two-column pages, wrapped figures and landscape tables are the risk spots | Walk the structure tree against the page for every float-heavy page; PAC reading-order view; a real screen reader | Tagging settings; float placement is NOT to be changed (that moves approved layout) | INVISIBLE, else report |
| 1.3.3 | Sensory Characteristics | Yes, rarely fails | Text must not rely only on shape, colour or position ("the red curve", "the box on the left") with no other identifier | Grep the text for colour and position words near figure references | Rewording would be CONTENT; an alt text that names which curve is which repairs the access problem without touching the wording | NEW-TEXT, else CONTENT |
| 1.4.1 | Use of Color | **Yes, mostly in figures** | Plots that tell curves apart by colour alone; coloured table cells; link colour as the only link cue | Look at each figure in grayscale; check hyperref options | In a figure: CONTENT (report). For links: PDF links are announced as links by assistive technology; colour-only links for sighted readers are a STYLE proposal | CONTENT / STYLE |
| 1.4.2 | Audio Control | No | | | | |
| 2.1.1 | Keyboard | Yes, trivially | Links and bookmarks work from the keyboard in a tagged PDF | Tab through links in Acrobat | Tagged build | INVISIBLE |
| 2.1.2 | No Keyboard Trap | No (static document) | | | | |
| 2.1.4 | Character Key Shortcuts | No | | | | |
| 2.2.1 | Timing Adjustable | No | | | | |
| 2.2.2 | Pause, Stop, Hide | No, unless animations are embedded (`animate` package) | | Check for embedded animation | | |
| 2.3.1 | Three Flashes | No, unless animation is embedded | | | | |
| 2.4.1 | Bypass Blocks | Yes | A long document needs a way to jump: bookmarks and tagged headings satisfy it | Bookmarks pane; headings list in a screen reader | hyperref bookmarks, tagged headings | INVISIBLE |
| 2.4.2 | Page Titled | **Yes** | PDF `/Title` is the dissertation's title and the viewer shows it instead of the file name | `pdf_tag_audit.py`; `pdfinfo` | `pdftitle`, `pdfdisplaydoctitle=true`; the title text is copied exactly from the title page | INVISIBLE |
| 2.4.3 | Focus Order | Yes | Tab order through links follows the structure | Tab through; `/Tabs /S` on pages | Tagged build sets it | INVISIBLE |
| 2.4.4 | Link Purpose (In Context) | Yes | Each link's purpose is clear from its text or context; bare URLs in a bibliography are acceptable where the URL is the information; a link annotation needs a text description for PDF/UA | List link annotations and their `/Contents` | Tagging supplies link structure; descriptions for URL links are NEW-TEXT | INVISIBLE / NEW-TEXT |
| 2.5.1 to 2.5.4 | Pointer Gestures, Pointer Cancellation, Label in Name, Motion Actuation | No | | | | |
| 3.1.1 | Language of Page | **Yes** | `/Lang` set on the document | `pdf_tag_audit.py` | `lang=en-US` in `\DocumentMetadata` or `pdflang` | INVISIBLE |
| 3.2.1 | On Focus | No | | | | |
| 3.2.2 | On Input | No | | | | |
| 3.3.1 | Error Identification | No (no forms) | | | | |
| 3.3.2 | Labels or Instructions | No (no forms) | | | | |
| 4.1.1 | Parsing | Treated as satisfied for PDF | W3C's own note says this criterion is obsolete; a well-formed tag tree covers it | veraPDF | | |
| 4.1.2 | Name, Role, Value | Yes | Links and any form field expose a role and a name | veraPDF; link annotation audit | Tagged build | INVISIBLE |

## Level AA

| SC | Name | Applies? | What it means here | How to test | Usual fix | Class |
|---|---|---|---|---|---|---|
| 1.2.4 | Captions (Live) | No | | | | |
| 1.2.5 | Audio Description (Prerecorded) | No, unless media is embedded | | | | |
| 1.3.4 | Orientation | Yes, trivially | Landscape pages (sideways tables) must not lock anything; a rotated page in a PDF is fine | Check that rotated pages are rotated pages, not rotated images of text | | |
| 1.3.5 | Identify Input Purpose | No (no forms) | | | | |
| 1.4.3 | Contrast (Minimum) | **Yes** | Text against its background at 4.5:1 (3:1 for large text): coloured link text, coloured headings, gray captions, text inside TikZ figures, watermarks | `contrast.py` on the actual colour values from the source or sampled from the page; never by eye | Body or link colours: STYLE proposal. Text that is part of a figure: CONTENT | STYLE / CONTENT |
| 1.4.4 | Resize Text | Yes, normally passes | Real text scales in any viewer | Confirm text is text, not images | | |
| 1.4.5 | Images of Text | **Yes** | Scanned pages, a table or equation pasted as a screenshot, a signed approval page inserted as an image, text-heavy figures | `pdfimages -list`; look at every raster figure that is mostly words | Alt text carrying the full text is the minimum; replacing the image is CONTENT. Text inside a chart or diagram that is essential to it is allowed | NEW-TEXT, else CONTENT |
| 1.4.10 | Reflow | Limited | A paged PDF is not expected to reflow like a web page; a correctly tagged PDF supports Acrobat's Reflow view, which is the practical test | Acrobat, View, Zoom, Reflow on sample pages | Tagged build | INVISIBLE |
| 1.4.11 | Non-text Contrast | **Yes, in figures** | The parts of a graphic needed to understand it (plot lines, markers, error bars, diagram strokes) at 3:1 against what they sit on | Sample the colours from each figure; `contrast.py` | CONTENT (report with the measured ratios) | CONTENT |
| 1.4.12 | Text Spacing | Not applicable to PDF | The criterion is written for markup languages that let a user override spacing | | | |
| 1.4.13 | Content on Hover or Focus | No, unless `pdfcomment`/tooltips are used | | Check for tooltip packages | | |
| 2.4.5 | Multiple Ways | Yes | More than one way to find content: table of contents with live links, plus bookmarks | Check both exist and land on the right pages | hyperref (linked TOC and bookmarks print the same; adding hyperref to a document that lacked it is LAYOUT-RISK) | INVISIBLE / LAYOUT-RISK |
| 2.4.6 | Headings and Labels | Yes | Headings describe their content; here it means the approved headings are tagged as headings, not reworded | Headings list from the tag tree against the TOC | Tagged build | INVISIBLE |
| 2.4.7 | Focus Visible | Viewer's job | | | | |
| 3.1.2 | Language of Parts | Yes if any passage is not English | Quotations, titles or abstracts in another language carry their own language tag | Search for non-English passages (front matter, epigraphs, bibliography titles are exempt as proper names or titles only when they are names) | Language markup on the span; invisible | INVISIBLE |
| 3.2.3 | Consistent Navigation | No (single document) | | | | |
| 3.2.4 | Consistent Identification | No | | | | |
| 3.3.3 | Error Suggestion | No | | | | |
| 3.3.4 | Error Prevention | No | | | | |
| 4.1.3 | Status Messages | No | | | | |

## Mathematics

WCAG has no criterion named "math". Equations are covered by 1.1.1 and 1.3.1:
an equation set in TeX is a run of glyphs with no structure, and a screen
reader that reads the raw text layer mangles fractions, sub- and superscripts,
accents and anything two-dimensional. The route this project knows how to
deliver is MathML attached to each tagged `/Formula` (lualatex, `luamml`,
`lua-unicode-math`, three passes), which is NEW-TEXT in the sense that it is
generated, not typed, and nothing visible changes if the fonts are held. The
catch is that `lua-unicode-math` replaces the math fonts, which is a visible
change, and on the course manual this method came from it was also what fixed accent order in the text
layer. Whether math can be made reachable here with no visible change is the
central open engineering question for each dissertation; see the tagging
engineer's agent file. If it cannot, the auditor states plainly what the
reader loses and the faculty lead decides.

## What a validator cannot tell you

- A figure with no alt text is tagged as decoration. veraPDF passes it. Only a
  count from the source catches it.
- `\includegraphics` with no `alt` is announced by its file name.
- Reading order. No checker verifies it.
- Whether an alt text is true.
- Contrast inside figures.

veraPDF and PAC check PDF/UA, which is stricter than WCAG 2.1 AA in places and
blind to it in others. Report the two separately: "WCAG 2.1 AA: these criteria,
this evidence" and "PDF/UA: validator result". Never certify conformance that
was not verified; say what needs a real checker or a person with a screen
reader.
