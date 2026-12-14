---
name: remediate-dissertation
description: The pipeline for bringing one committee-approved LaTeX dissertation to WCAG 2.1 AA
  without changing its wording or figures - intake, minimum-requirements audit, a gate with the faculty lead,
  then chapter-by-chapter remediation with checkpoints, a closing whole-document verification and
  the student's review packet. Use whenever the faculty lead hands over a dissertation, asks what a
  dissertation needs for accessibility, or asks to continue, resume or check a case.
---

# Remediate a dissertation

You orchestrate. You run tools, spawn **one agent at a time**, read each
agent's summary block, record state, and commit. You do not read chapter
sources or page through PDFs yourself, and you never edit under `working/`
or `approved/`. The rules in `CLAUDE.md` apply throughout.

`PY` below is the Python interpreter for this machine: the one named in
`CLAUDE.local.md` if that file exists, otherwise `python`. `<c>` is the case
name. On a machine that has not run this project before, run
`PY tools/check_setup.py` first and resolve what it reports (see `SETUP.md`).

The faculty lead's guide is `Faculty-README.md`. It tells them what to type
("Start a new case called X", "Seal X and begin", "Go ahead", "Continue X",
"What is the status of X?", "Run the final check on X", "Check that my machine
is set up", "Make a clean copy of this project to share", which is
`PY tools/make_share_copy.py`; never zip or copy the project folder any other
way, because `cases/` holds student work). Respond to those phrases as that guide promises; if you change
what a step does, change the guide too.

## Pickup (every session, before anything else)

```
PY tools/state.py show <c>
PY tools/ledger.py verify <c>
git -C cases/<c> status --short
```

- `verify` FAIL: stop. Something changed `working/` or `approved/` outside
  the ledger, or an `apply` was cut off between writing the file and
  recording it. Read the listed files, then `PY tools/ledger.py rebuild <c>`
  (the old copy is kept as `working.bak-*`) and verify again. If
  `approved/` itself changed, tell the faculty lead before doing anything.
- A stage at `started` was interrupted. Its agent may have left a partial
  report and some ledger entries; both are valid as far as they go. Re-spawn
  that one agent with the instruction "resume: your report so far is at
  <path>, ledger entries so far are C-xxxx to C-yyyy for this chapter; do
  not redo what is recorded". Never restart a chapter from the top.
- Then continue from `state.py next`.

Every stage: `state.py set <c> <chapter> <stage> started` before, `done`
after its output file exists. Reports go to `cases/<c>/reports/<chapter>/`.

## Phase 0: chapter "00", the whole document

Ask the faculty lead for a short case name if none was given (no student name in
it unless they want that).

Before intake, ask the faculty lead the two questions in `Faculty-README.md`,
"Ask the student first": is a patent application planned or pending for
anything in the dissertation, and is it (or will it be) under an embargo? If
the answer to either is yes or unsure, stop: open none of the student's files
until the faculty lead says the university's technology transfer office has
been consulted and the case may go ahead. Record the answer as the note when
you mark `baseline-build` started (`--note "patent/embargo: <answer>"`), so
`state.py show` carries it into every later session.

1. **Intake.** Two ways, the faculty lead's choice:
   - *Two folders (the default).* `PY tools/case_init.py <c> --empty` makes
     `approved/` (the untouched original), `working/` (the copy to edit) and
     `original-recheck/` (empty until the end). The faculty lead copies the
     thesis into `approved/` and the same files into `working/`, then says to
     seal: `PY tools/case_init.py <c> --seal [--pdf <name>]`. Sealing refuses
     unless the two copies are identical.
   - *One upload folder.* `PY tools/case_init.py <c> <upload folder> [--pdf approved.pdf]`
     makes both copies itself.

   Then read what arrived: confirm there is a main `.tex`, the class file,
   the bibliography, the figures, and the approved PDF (its path inside
   `approved/` is `approved_pdf` in `state.json`). If the source is
   incomplete or there is no PDF, stop and tell the faculty lead what is
   missing.
2. **`baseline-build`.** Build the *untouched* working copy with the
   student's own engine and pass sequence (find them from the log, a
   Makefile, a latexmkrc, or the PDF's producer string), always with
   `-output-directory=cases/<c>/build/baseline` so nothing lands beside the
   sources. Then
   `PY tools/fidelity_check.py approved/<approved_pdf> build/baseline/main.pdf --raster --out reports/00/baseline-vs-approved.md`.
   Identical: good. Not identical: this is environment drift (a different TeX
   release than the student's), it is not ours to fix, and the faculty lead needs to know
   before anything else, because it limits what "unchanged" can mean. Write
   `cases/<c>/BUILD.md` with the baseline recipe.
3. **`document-audit`.** Spawn `wcag-auditor`, DOCUMENT mode, on the approved
   PDF and the working source. Output `reports/00/audit-document.md`. Record
   its chapter list: `PY tools/state.py chapters <c> 01:<name> 02:<name> ...`
   (front matter belongs to 00; appendices and the bibliography are chapters).
4. **`requirements-report`.** Write `deliverables/REQUIREMENTS.md` from the
   auditor's report, using `templates/REQUIREMENTS.template.md`: the minimum
   set of changes for WCAG 2.1 AA, by class, with counts per chapter (how
   many figures need alt text, how many tables need headers), the
   content-level failures found so far, and the open engineering questions.
   This is the first deliverable and it must stand alone.
5. **`faculty-gate`.** Stop and give the faculty lead the requirements report: the counts,
   the content-level items, the style proposals, the expected size of the
   job in chapters. Do not go on until they say to. Record what they
   decide in `cases/<c>/DECISIONS.md` (dated, in their words).
6. **`tagging-route`.** Spawn `tagging-engineer`, ROUTE mode. Output
   `reports/00/route.md`. If it returns DECISION NEEDED (a package conflict,
   a moved page break, a math-font change), stop and put the options and
   measurements to the faculty lead. Record the decision in `DECISIONS.md`. Never choose
   a visible change for them.
7. **`preamble`.** The engineer's chapter-00 entries are applied (it may have
   done this in step 6; if a decision was pending, re-spawn it to apply the
   chosen route). Front-matter figures and tables, if any, go through the
   chapter stages below as chapter 00.
8. **`fidelity`.** Full build by the chosen recipe into `build/remediated/`.
   Spawn `fidelity-verifier`, FINAL mode scope (whole document), output
   `reports/00/fidelity.md`. Anything but "identical except listed changes"
   goes to the faculty lead before chapter 01. Then render and commit:
   `PY tools/ledger.py render <c>`; `git -C cases/<c> add -A`;
   `git -C cases/<c> commit -m "00: route, preamble, baseline fidelity"`.

## Phase 1: chapters, one at a time, in order

For each chapter, in order, never two at once:

1. **`audit`.** Spawn `wcag-auditor`, CHAPTER mode. Give it the chapter id,
   name, source files and page range, and the current remediated PDF. Output
   `reports/<ch>/audit.md`.
2. **`structure`.** Spawn `tagging-engineer`, CHAPTER mode, with the audit.
   Output `reports/<ch>/structure.md`. Skip (mark `skipped`) if the audit has
   no INVISIBLE or non-figure NEW-TEXT findings.
3. **`alt-text`.** Spawn `alt-text-writer` with the audit. Output
   `reports/<ch>/alt-text.md`. Skip if the chapter has no figures.
4. **`build`.** Build by `BUILD.md`. With `\include`d chapters, a
   chapter-only build (`\includeonly` injected on the command line, reusing
   the full build's aux files) is enough here; do a full build at least
   every third chapter and whenever the engineer touched the preamble. Run
   `PY tools/pdf_tag_audit.py --expect-figures N <pdf>`.
5. **`fidelity`.** Spawn `fidelity-verifier`, CHAPTER mode, with the page
   range. Output `reports/<ch>/fidelity.md`. BLOCKING findings: have the
   responsible entry reverted (`ledger.py revert`, with the reason), re-run
   the one agent for that item, and verify again. Two failed attempts on the
   same item: leave it reverted, record it as open, move on, tell the faculty lead at the
   end of the chapter.
6. **`checkpoint`.** `PY tools/ledger.py verify <c>`;
   `PY tools/ledger.py render <c>`; commit the case repository with the
   message `<ch> <name>: n entries (alt n, tables n, ...), fidelity <verdict>`.
   Then one line to the faculty lead: chapter, counts, verdict, anything open.

To correct only the words of an entry's notes for the student (`why`,
`where`, `student_check`), use `PY tools/ledger.py amend <c> notes.json`, not
revert and re-apply: the entry keeps its id, the old text is kept in the
ledger, and `working/` is not touched. Revert is for the change itself.

After the checkpoint the chapter is durable: the ledger, the reports and
`deliverables/CHANGES.md` are current through it. If the session ends here,
nothing is lost and the next session starts at the next chapter.

Between chapters, if the faculty lead gave a budget or a stopping point, honor it. If a
usage warning appears, finish the current stage, checkpoint, and stop with a
note of where to resume; do not start a new agent you may not be able to
finish.

## Phase 2: chapter "ZZ", the closing pass

1. **`full-build`.** Clean full build by `BUILD.md` into
   `build/remediated/`, from an empty build directory, all passes. Copy the
   PDF to `deliverables/<c>-accessible.pdf` and archive `working/` to
   `deliverables/<c>-source-accessible.zip`. Run
   `PY tools/source_diff.py <c>`, which writes
   `deliverables/SOURCE-DIFF.txt`: a plain line-by-line comparison of every
   LaTeX file, original against accessible, for the student to read (run it
   again if the ledger changes later in the closing pass, and have the
   packet writer list it in `README-FIRST.md`). If veraPDF is installed, run it
   on the PDF and keep its reports in `reports/ZZ/`; a failure goes to the
   faculty lead with options, like any other finding. If the accessible
   build uses a different engine or different commands than the student's
   own, write `cases/<c>/CHANGES-NOTE.md`: what the student needs installed
   and the exact commands to build the accessible PDF themselves, in the
   student-facing style. `ledger.py render` puts that file at the top of
   `CHANGES.md`. Run the commands as written in a fresh unzip of the source
   archive before relying on them.
2. **`final-audit`.** Spawn `wcag-auditor`, FINAL mode. Output
   `reports/ZZ/audit-final.md`.
3. **`final-fidelity`.** Spawn `fidelity-verifier`, FINAL mode. Output
   `reports/ZZ/fidelity-final.md`. A BLOCKING finding here stops the case.
4. **`content-level-report`** and 5. **`student-packet`.** Spawn
   `student-packet-writer`, WRITE mode. It produces `STUDENT-REVIEW.md`,
   `CONTENT-LEVEL-ISSUES.md`, `VERIFICATION.md` and `README-FIRST.md` in
   `deliverables/`.
6. **`cold-read`.** Spawn `student-packet-writer` again, COLD-READ mode,
   given only `deliverables/`. Fix what it finds (re-spawn WRITE with the
   findings), once.
7. **`original-recheck`.** This one needs the faculty lead. Ask them to copy
   the original thesis files again, fresh from wherever they keep them, into
   `cases/<c>/original-recheck/`. Then run `PY tools/final_check.py <c>`.
   It checks, without trusting the ledger, that `approved/` never changed,
   that every character of every original text file is still in the edited
   file in order, that nothing original was commented out or switched off,
   that every binary file is identical, and (through `fidelity_check.py`)
   that the two PDFs have the same words and images. Report its five verdict
   lines verbatim. Every REVIEW item it lists (inserted code that could
   disable or redefine content) is shown to the faculty lead with the ledger
   entry that inserted it. Anything but PASS stops the case. Never copy files
   into `original-recheck/` yourself: the point of the step is that the copy
   comes from outside the project.

Final commit. Then report to the faculty lead: both verdicts (WCAG as far as verified;
fidelity), the counts, the content-level items, every decision still hers,
what was not verified and needs veraPDF, PAC, Acrobat or a listener, and the
path of `deliverables/`.

## If the work has to stop early

A partial case is still useful. At any checkpoint, `deliverables/` can be
made honest by spawning `student-packet-writer` in WRITE mode with the list
of completed chapters: every document then opens by saying which chapters are
covered. Do this only when the faculty lead asks for a partial hand-back.

## What goes to the student

`deliverables/`: `README-FIRST.md`, `STUDENT-REVIEW.md`, `CHANGES.md`, `FINAL-CHECK.md`,
`CONTENT-LEVEL-ISSUES.md`, `VERIFICATION.md`, `REQUIREMENTS.md`,
`SOURCE-DIFF.txt`, the
accessible PDF and the accessible source. The faculty lead sends it; you do not.
