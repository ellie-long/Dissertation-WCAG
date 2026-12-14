# Screen-reader quick start, for someone who has never used one

Source material for the student packet's "hear it yourself" section. Tested
on the source project: Windows with NVDA, and Adobe Acrobat's accessibility
checker. **Not tested there:** macOS VoiceOver, JAWS, Linux Orca, mobile.
Those rows come from the tools' documentation. Say so when you use them.

Open the PDF in **Adobe Acrobat Reader** (free). Browser PDF viewers and
macOS Preview do not pass equation MathML to a screen reader.

## Windows: NVDA (free, nvaccess.org)

| Action | Keys |
|---|---|
| Start NVDA | `Ctrl+Alt+N` |
| Stop speech at once | `Ctrl` |
| Pause or resume | `Shift` |
| Read line by line | `Down` / `Up` |
| Read continuously from here | `NVDA+Down` |
| List headings, links | `NVDA+F7` |
| Next heading | `H` |
| Next graphic | `G` |
| Next table | `T`; then `Ctrl+Alt+arrows` to move by cell |
| Quit NVDA | `NVDA+Q`, then `Enter` |

The NVDA key is `Insert`, or `Caps Lock` if chosen at setup. Slow the speech
rate first: `NVDA+Ctrl+Left/Right` to select "rate", then `NVDA+Ctrl+Up/Down`.

**NVDA cannot speak mathematics without an add-on.** Install MathCAT or
Access8Math from NVDA menu, Tools, Add-on Store, then restart NVDA. Without
one, equations sound like markup; that is the missing add-on, not the
document.

## macOS: VoiceOver (built in; from documentation, not tested)

| Action | Keys |
|---|---|
| Turn on or off | `Cmd+F5` |
| Pause or resume | `Ctrl` |
| Next or previous item | `VO+Right` / `VO+Left` |
| Read from here | `VO+A` |
| Rotor (headings, links) | `VO+U`, then `Left/Right` |

`VO` is `Control+Option` held together.

## What a correct file sounds like

- On opening, the document's title is announced, not its file name.
- Moving by heading visits chapters and sections in the order of the table
  of contents.
- At a figure, the reader says "graphic" and then the description, then the
  caption.
- In a table with marked headers, moving across a row announces the column
  heading before each value.
- An equation with MathML and a math add-on is read as mathematics
  ("fraction, n plus minus n minus, over ...") and can be stepped into with
  the arrow keys.

## Checkers the student can run alone (all free)

| Tool | What it checks | Where |
|---|---|---|
| Acrobat accessibility check | Tags, title, language, alt text present, table headers | Acrobat (full, not Reader): All tools, Prepare for accessibility, Check for accessibility |
| PAC (PDF Accessibility Checker) | PDF/UA and WCAG machine checks, a screen-reader preview of the tag tree and reading order | pac.pdf-accessibility.org, Windows only |
| veraPDF | PDF/UA validation | verapdf.org, needs Java |

Acrobat's check always leaves two items marked "needs manual check", reading
order and color contrast, even on a correct file. That is expected and is
not a failure.

None of them can tell whether a description is true, whether reading order
makes sense, or whether a figure with no description was silently marked as
decoration.

## Honest limits

Mathematics in PDF is the least mature part of document accessibility.
Correct MathML in the file still depends on the viewer passing it on and the
screen reader speaking it. If equations do not read well on the student's
setup, that may be the ecosystem and not the document; the tag tree
(`pdf_tag_audit.py --math`) is the ground truth for what the file contains.
