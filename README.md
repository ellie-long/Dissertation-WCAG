# Dissertation-WCAG

Take a dissertation that a committee has already approved, and make its PDF
meet WCAG 2.1 Level AA without changing a word or a figure.

The method comes from the accessibility work on a physics course manual
at the University of New Hampshire (tagged PDF/UA-2 output from LaTeX, alt text on every figure, MathML on every
equation). The difference here is that the document is frozen: everything
that is added has to be invisible on the page, recorded, and provable.

## What comes out

For each dissertation, a folder for the student:

| File | What it is |
|---|---|
| `REQUIREMENTS.md` | The minimum the dissertation needs for WCAG 2.1 AA. Produced first, before anything is changed. |
| `<case>-accessible.pdf` | The remediated PDF. |
| `<case>-source-accessible.zip` | The LaTeX source with the additions. |
| `CHANGES.md` | Every addition, with the text before and after. Complete by construction. |
| `SOURCE-DIFF.txt` | A plain line-by-line comparison of every LaTeX file, original against accessible. |
| `STUDENT-REVIEW.md` | What the student works through, alone, to approve each addition. |
| `CONTENT-LEVEL-ISSUES.md` | Problems that could only be fixed by changing approved content, and so were not. |
| `VERIFICATION.md` | The proof that nothing else changed, and how the student can check it. |

## How the guarantee works

- The student's upload is copied to `cases/<case>/approved/`, hashed, and set
  read-only. It is never edited.
- A second copy, `working/`, is changed only by `tools/ledger.py apply`,
  which edits the file and records the edit in `changes.json` in one step.
- `tools/ledger.py verify` replays `changes.json` onto the approved copy and
  compares the result with `working/` byte for byte.
- `tools/fidelity_check.py` compares the approved PDF and the remediated PDF:
  every word in order, every glyph by font, character, size and position,
  every embedded image by its pixels, every page as a rendered image.
- At the end, the faculty lead copies the original files in again, fresh, and
  `tools/final_check.py` confirms without relying on the change record that
  the locked copy never changed and that every character of the original is
  still present, in order, and not commented out.
- A separate agent that did none of the work re-does these checks and reads
  every ledger entry looking for a change that does more than it says.

## The student's rights

Everything this process adds to a dissertation becomes part of the student's
dissertation and belongs to the student; the faculty lead and this project
claim no rights in it. Nothing is published: the case stays on the faculty
lead's computer, and Claude reads it under the terms of the faculty lead's
Claude account. Embargoes and patent plans are unaffected, but ask about them
before starting (`Faculty-README.md`, "Ask the student first").

## How the work is paced

One chapter at a time, in order. Each chapter gets an audit, structural
fixes, figure descriptions, a build and a fidelity check, each by its own
agent, one after another. Every stage is marked in `state.json` before and
after, every chapter ends with a commit in the case's own local repository,
and `working/` can be regenerated from the ledger. A session that is cut off
loses at most the stage it was in.

## Running it

**Faculty running a dissertation: start with `Faculty-README.md`.**

First time on a machine: read `SETUP.md` and run `python tools/check_setup.py`.

Open this folder in Claude Code and say "start a new case called `smith-2026`".
You get `cases/smith-2026/` with two empty folders. Copy the thesis (source and
approved PDF) into `approved/`, the untouched original, and the same files
into `working/`, the copy that will be edited. Say "seal the case and begin."
The `remediate-dissertation` skill takes it from there and stops for you after
the requirements report and at any decision that would change something
visible. When the work is finished you copy the original files once more into
`original-recheck/` and say "run the final check."

To continue a case: "Continue `smith-2026`."

## Layout

```
CLAUDE.md                       rules every session loads
Faculty-README.md               step-by-step guide for the faculty member running a case
SETUP.md                        what a new machine needs, and how to run a case
STATUS.md                       what has and has not been tested; the hard problems
LICENSE                         CC0 1.0 (public domain dedication)
.claude/agents/                 wcag-auditor, tagging-engineer, alt-text-writer,
                                fidelity-verifier, student-packet-writer
.claude/skills/remediate-dissertation/
.claude/reference/              the WCAG 2.1 AA checklist, the DOJ rule, tagging lessons,
                                snippets, screen-reader quick start
tools/                          check_setup, make_share_copy, case_init, ledger, state,
                                fidelity_check, final_check, source_diff, figure_inventory,
                                pdf_tag_audit, pdf_text_audit, contrast
templates/                      skeletons of the student-facing documents
tests/toy-thesis/               a four-page fixture for trying the pipeline
cases/                          one folder per dissertation (gitignored, private)
```

## Status

Built 2026-12-11. One real dissertation has been through the whole pipeline
(December 2026); the files were revised afterwards and re-run on the toy
thesis and on that dissertation, but not yet on a second one. See
`STATUS.md` for what has and has not been tested, and
`.claude/reference/tagging-lessons.md` for what is proven.

## License

Released under CC0 1.0 (see `LICENSE`): use it, change it and share it
freely, with no credit needed. The DOJ rule in `.claude/reference/` is a US
government work, already in the public domain, and is included as is.
