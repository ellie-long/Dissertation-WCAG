# Setting this up on your own machine

For a faculty member who has been handed this folder and has a student with
an approved dissertation that now needs to meet WCAG 2.1 AA.

## What you need

| | Why | Notes |
|---|---|---|
| Claude Code | Runs the agents and the pipeline | Open this folder as the project. The agents and the skill are in `.claude/` and load by themselves. |
| A current TeX distribution | Builds the dissertation, tagged | TeX Live or MiKTeX, **2025 or later, fully updated**. PDF tagging in LaTeX is new and improves with each release; an old installation will not work. Both `pdflatex` and `lualatex` are needed. |
| Python 3.9 or later, with `pypdf` and `Pillow` | The checking tools | `pip install pypdf Pillow` |
| poppler (`pdftoppm`, `pdfinfo`, `pdfimages`, `pdffonts`) | Renders pages for comparison | Comes with MiKTeX. On macOS `brew install poppler`; on Linux `poppler-utils`. |
| git | A checkpoint after every chapter | Each dissertation gets its own local repository. Nothing is pushed anywhere. |
| From the student | The complete LaTeX source and the approved PDF | Everything needed to compile: class file, chapters, figures, bibliography. A PDF alone is not enough for this pipeline. |

Optional: veraPDF (verapdf.org) and, on Windows, PAC
(pac.pdf-accessibility.org) for independent validation. Adobe Acrobat for its
accessibility checker.

## Installing, by operating system

| | Windows | macOS | Linux |
|---|---|---|---|
| TeX | MiKTeX (miktex.org) or TeX Live; then update all packages | MacTeX (tug.org/mactex); then `sudo tlmgr update --self --all` | TeX Live from tug.org (distribution packages are often too old); then `tlmgr update --self --all` |
| Python | python.org installer, or Anaconda | `brew install python` or python.org | usually present as `python3` |
| Libraries | `pip install pypdf Pillow` | `pip3 install pypdf Pillow` | `pip3 install pypdf Pillow` |
| poppler | included with MiKTeX | `brew install poppler` | `sudo apt install poppler-utils` or equivalent |
| git | git-scm.com | included with Xcode command-line tools | from your package manager |

Only Windows with MiKTeX has been tested so far.

If the folder came to you as a copy from a colleague: make sure `cases/` is
empty and delete any `CLAUDE.local.md` before you start (see
`Faculty-README.md`).

## Check the machine

```
python tools/check_setup.py
```

It lists what is present and what is missing. Then try the pipeline on the
four-page test thesis, which takes a few minutes and costs little:

> In Claude Code: "Run the pipeline on the toy thesis in `tests/toy-thesis`,
> approved PDF `tests/toy-thesis-approved.pdf`, case name `toy`."

If your machine has quirks (a Python that is not on the PATH, TeX binaries in
an odd place), tell Claude once and ask it to write them to
`CLAUDE.local.md`. That file is read at the start of every session and is not
shared.

## Running a real dissertation

1. In Claude Code: "Start a new case called `<short-name>`." This creates
   `cases/<short-name>/` with empty folders.
2. Copy the student's complete source and the approved PDF into
   `cases/<short-name>/approved/` (the untouched original), and copy the same
   files into `cases/<short-name>/working/` (the copy that will be edited).
   Then: "Seal the case and begin." Sealing checks that the two copies match,
   fingerprints the original, and locks it. Keep your own copy of the
   original somewhere outside this folder; you will need it once more at the
   end.
3. You will get a requirements report first: what the dissertation needs, how
   much of it is invisible, and what cannot be fixed without changing
   approved content. Nothing is changed before you say to go on.
4. You will be asked to decide anything that would change how a page looks.
   The agents do not make those calls.
5. The work proceeds one chapter at a time and saves after each. If a session
   ends or you hit a usage limit, open the folder again and say
   "Continue `<short-name>`."
6. When the work is finished you will be asked to copy the original files
   once more, fresh from your own copy, into
   `cases/<short-name>/original-recheck/`. The final check then confirms that
   the locked original never changed and that the edited files still contain
   every character of the original, in order, with nothing altered, removed
   or commented out. Do this copy yourself; it is the one step that should
   not be delegated.
7. `cases/<short-name>/deliverables/` is the folder for the
   student. Read `README-FIRST.md` in it before you send it.

## What it costs

Each chapter runs four agents in sequence (audit, structure, figure
descriptions, fidelity check). Figures are the expensive part, because each
one has to be looked at. A figure-heavy chapter costs several times a
text-heavy one. The requirements report gives per-chapter counts before any
of that is spent.

## What this does not do

- It does not change wording or figures, ever. Problems that need that are
  reported, not fixed.
- It does not certify legal compliance. It reports against WCAG 2.1 AA, says
  what was verified and how, and says what still needs a validator or a
  person with a screen reader.
- It does not work from a PDF alone, or from Word.
- It has not yet been run on many dissertations. Thesis classes vary, and the
  first one from a new template may hit a package that the tagging code does
  not support yet. When that happens the pipeline stops and tells you.

## Passing it on

To give this project to another faculty member, run
`python tools/make_share_copy.py` (or ask Claude to make a clean copy to
share). It writes a zip that leaves out `cases/`, `CLAUDE.local.md` and
version history. Do not zip the folder by hand.

## Privacy

Dissertations stay on your machine, under `cases/`, which this project's git
configuration ignores. Claude reads the dissertation in order to work on it,
under whatever data terms your Claude account has. The agents are instructed
not to send dissertation content to any other outside service.
