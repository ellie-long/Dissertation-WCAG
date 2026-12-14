# Status

What has been tested, what has not, and the problems most likely to come up
on the next dissertation. Built 2026-12-11; revised after the first real
case, 2026-12-14, and re-run since.

## Tested on one real dissertation

Start to finish, December 2026. What it taught is in
`.claude/reference/tagging-lessons.md`, "Proven on the first real
dissertation".

- Every phase of the skill and all five agents ran, including pickup after
  interrupted sessions, the cold read, and `final_check.py` on a fresh copy
  of the original supplied by the faculty lead.
- The document was a `report`-class physics dissertation built with pdflatex
  and bibtex, with chapters brought in by `\input`. The tagged lualatex
  build matched the approved PDF with no visible change and passed veraPDF
  (PDF/UA-2 and both WTPDF profiles) after one font-width fix.
- Never run on that case, by anyone: PAC, Acrobat's accessibility checker,
  any screen reader, a TeX Live build.
- The agent files, the skill and three tools were revised during and after
  that case. The revised versions have since been run, start to finish, on
  the toy thesis and on the same dissertation again. They have not yet been
  run on a second dissertation.

## Tested earlier, on the four-page toy thesis only

- `case_init`, `ledger apply / verify / rebuild / revert / render`, `state`,
  `figure_inventory`, `contrast` all ran. `verify` caught a line appended to
  a working file outside the ledger, and `rebuild` restored it.
- The two-folder intake (`--empty`, then `--seal`) refused mismatched copies.
  `final_check.py` passed honest edits, and failed a *recorded* edit that
  commented out a line and one that changed a digit, which `ledger verify`
  alone had passed. It also failed when `approved/` was altered.
- Tagging by command-line injection built on pdflatex and on lualatex with
  the source untouched apart from one `alt=` key. Results are tabulated in
  `tagging-lessons.md`. Pages were close to the untagged build but not
  pixel-identical, and nobody has looked at why.

## Not tested at all

- **One case is one case.** The agent files and the skill have been through
  one dissertation. Expect to revise them again on the next; when you do,
  change the files, not just the behavior of one session.
- No university thesis class (the first case used plain `report`), no
  `\includeonly` chapter build, no non-UTF-8 source file, no document with
  many figures or tables, no `biblatex`.
- `tools/source_diff.py` was written after the first case from a one-off
  script and checked against that case's output only.
- `figure_inventory.py` is a pattern matcher. It has seen a handful of
  pictures in two documents. Subfigures, custom figure macros, `\input`-ed
  TikZ and `pdfpages` need checking against a real List of Figures.
- `.claude/settings.json` denies Edit on `cases/*/approved/**` and
  `cases/*/working/**`. Whether that pattern fires as intended has not been
  checked. Bash can still write there, so the rule in `CLAUDE.md` is what
  actually protects those folders.
- Nothing has been run on macOS or Linux.

## The hard problems, in the order they will bite

1. **Tagging without moving the page.** Turning tagging on changes the
   engine's output, sometimes by a fraction of a point. Over 200 pages that
   can move a page break, which changes the page numbers printed in the
   table of contents, which is wording. `fidelity_check.py` will catch it.
   On the first case it was solved with a set of small compatibility files
   loaded only by the tagged build, found one measured difference at a time;
   expect the same kind of work, with different files, on the next
   document. Measure first, and bring the faculty lead numbers, not guesses.
2. **Math.** On the first case lualatex with luamml produced MathML with the
   approved fonts, without `lua-unicode-math`, but the MathML needed repairs
   in every chapter. Audit it chapter by chapter. This area changes with
   every LaTeX release: read the installed documentation
   (`texdoc latex-lab-math`, `texdoc luamml`, `texdoc tagpdf`) instead of
   trusting any note, including this one.
3. **Thesis classes.** University templates commonly load packages the
   tagging code cannot work with out of the box (`titlesec` above all). On
   the first case `titlesec` was kept and worked around invisibly. Removing
   a package is a visible change and a stop-and-ask.
4. **Environment drift.** If compiling the untouched source here does not
   reproduce the student's PDF, "unchanged" has two meanings. The baseline
   build in Phase 0 exists to find this out on day one.
5. **Alt text for research figures.** It is the only new wording, the
   committee never saw it, and it describes work at the edge of someone's
   field. The writer may add no claim the dissertation does not make, and
   must flag what it could not identify instead of guessing.
6. **Token cost.** Figures have to be looked at, and looking is expensive.
   One chapter at a time, one agent at a time, text first, checkpoint after
   every chapter. A session that dies mid-chapter must cost at most the
   current stage.

## After each case

- Update `.claude/reference/tagging-lessons.md` in general terms, with
  nothing that identifies the dissertation or the student ("Still not
  known" becomes known).
- Add what you learned about that thesis class to
  `.claude/reference/thesis-classes.md` (create it if it is not there), so
  the next person with the same template starts ahead.
- Update this file.
