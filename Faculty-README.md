# Faculty guide: making an approved dissertation accessible

Your student's dissertation has been approved by the committee, and the PDF
now also has to meet WCAG 2.1 Level AA, the accessibility standard public
universities are required to meet. This folder runs that conversion with
Claude Code. It adds what the standard needs (document structure, figure
descriptions, table headings, document information) without changing a word
or a figure, keeps a record of every addition for the student to approve, and
checks at the end that nothing the committee approved was altered.

You do not need to know anything about WCAG to run it. You do need to make a
few decisions along the way, and to copy files twice.

**Status, honestly:** the full process has been run on one real
dissertation, and the files were revised and re-run on it. `STATUS.md`
lists what has and has not been tested. Thesis templates vary, and the
first one from a new template may stop with a question. That is expected;
see "If it stops" below.

## Getting this folder onto your computer

You were probably given this as a zip file or a shared folder. Put the whole
`Dissertation-WCAG` folder anywhere on your own computer, keeping its
structure exactly as it came (including the folder named `.claude`, which
your file manager may hide; it holds the agents). Each faculty member runs
their own copy on their own machine. Nothing in it connects back to the
person who gave it to you.

Before your first case, look for two things that should not be there. If the
folder was shared the recommended way they will not be, but check:

- **`cases/` should be empty** (apart from a file called `.gitkeep`). Anything
  else in it is someone else's student's dissertation. Do not open it; tell
  the person who sent it, and delete it.
- **There should be no file named `CLAUDE.local.md`** at the top level. It
  describes the sender's computer, not yours. Delete it; Claude will create
  one for your machine during setup.

Then open the folder in Claude Code: start Claude Code, choose "open folder"
(or `cd` into the folder in a terminal and run `claude`), and select
`Dissertation-WCAG` itself, not a folder above or inside it. The agents only
load when this folder is the one that is open.

The process was developed on Windows. It is written to run on macOS and Linux
as well, but has not been tested there; if something fails on those systems,
tell Claude what you see and it can usually adapt.

## What you need

**From the student**

- The complete LaTeX source: every file needed to compile the dissertation
  (main file, chapters, class and style files, figures, bibliography).
- The PDF the committee approved.

A PDF alone, or a Word document, will not work with this process.

**Ask the student first: patents and embargoes**

Claude reads the dissertation in order to work on it, so its text is
processed by Anthropic under the terms of your Claude account. Nothing is
published. Before you start, ask the student two questions:

- Is a patent application planned or pending for anything in the
  dissertation?
- Is the dissertation under an embargo (a delayed public release), or will
  it be?

If the answer to either is yes, or the student is unsure, talk to your
university's technology transfer office before running the case. In every
case, check that your Claude account is one your university allows for
unpublished research.

Everything this process adds becomes part of the student's dissertation and
belongs to the student. An embargo applies to the accessible PDF exactly as
it would have to the original: the student submits it through the Graduate
School in the usual way.

**On your computer** (one-time setup; details in `SETUP.md`)

- Claude Code.
- A TeX distribution from 2025 or later, fully updated (TeX Live or MiKTeX).
  Older installations cannot produce accessible PDFs.
- Python 3.9 or later with two libraries: `pip install pypdf Pillow`.
- git.

To check your computer, open this folder in Claude Code and type:

> Check that my machine is set up for this project.

Claude runs the setup check, tells you what, if anything, is missing, and
notes the particulars of your computer in a file called `CLAUDE.local.md` so
it does not have to ask again. Then try the whole process once on the small
sample thesis that comes with the folder (about four pages; it takes a few
minutes):

> Run the pipeline on the toy thesis as a practice case called toy.

When it finishes, look through `cases/toy/deliverables/` to see what a
student will receive, then delete `cases/toy/`.

## The process at a glance

1. Create a case and copy the dissertation into two folders.
2. Claude reports what the dissertation needs. Nothing has been changed yet.
3. You say go. Claude works through the dissertation one chapter at a time.
4. You copy the original files in once more, and the final check runs.
5. You send the student the results folder.

Keep your own copy of the student's original files somewhere outside this
folder throughout. You will need it again in step 4.

## Step 1: Create the case and copy the files

Open this folder (`Dissertation-WCAG`) in Claude Code and type, with a short
name of your choosing (it need not include the student's name):

> Start a new case called smith-2026.

This creates `cases/smith-2026/` containing three empty folders that matter
to you:

| Folder | What you put in it | When |
|---|---|---|
| `approved/` | The dissertation exactly as approved: all source files and the approved PDF. This copy is never edited. | Now |
| `working/` | The same files again. This is the copy that gets edited. | Now |
| `original-recheck/` | Leave empty. | Step 4 |

Copy the files into `approved/` and into `working/` using your file manager,
keeping the student's folder structure. Then type:

> Seal smith-2026 and begin.

Sealing confirms the two copies are identical, records a fingerprint of every
original file, and locks `approved/`. If the two copies differ, it tells you
which files and stops. From this point on, do not edit anything in
`approved/` or `working/` by hand.

If there is more than one PDF at the top of the folder, tell Claude which one
is the approved dissertation.

## Step 2: Read the requirements report

Claude first compiles the untouched dissertation, audits it, and writes
`cases/smith-2026/deliverables/REQUIREMENTS.md`. Then it stops and summarizes
for you:

- what the PDF is missing now;
- the minimum that has to be added, with counts per chapter (how many figures
  need descriptions, how many tables need headings marked);
- which problems **cannot** be fixed without changing approved content, for
  example a plot that distinguishes curves only by color. These will be
  reported to the student and left as they are;
- any technical question that needs your decision.

Nothing in the dissertation has been changed at this point. The per-chapter
counts also tell you roughly how much work, and usage, lies ahead: figures
are the expensive part, because each one has to be looked at.

When you are ready:

> Go ahead.

## Step 3: Let it work, and answer when asked

Claude works through the chapters in order. For each chapter it audits,
marks up tables and structure, writes a description for every figure, builds
the PDF, and has a separate checker confirm that the chapter's pages still
match the original. It saves after every chapter and gives you a one-line
status.

**You will be asked to decide** whenever a fix would change how a page looks.
Claude does not make these calls. Typical cases:

- The thesis template uses a package that conflicts with accessible output,
  and working around it would shift spacing slightly.
- Making equations readable by screen readers would require different math
  fonts.
- Turning on accessibility features moves a line or page break somewhere.

Each time you get the options and what was measured. If you are unsure, the
conservative answer is "do not change anything visible; report it instead."

**Stopping and resuming.** You can close the session at any time, and if you
reach a usage limit the session will end by itself. Nothing is lost beyond
the step in progress. To pick up again, open the folder and type:

> Continue smith-2026.

To see where things stand without resuming:

> What is the status of smith-2026?

## Step 4: Copy the original in again and run the final check

When Claude reports that the conversion is complete, take the student's
original files from your own copy (not from the `approved/` folder) and copy
them into `cases/smith-2026/original-recheck/`. Do this yourself; it is the
one step that should come from outside the process. Then type:

> Run the final check on smith-2026.

You get five results:

| Check | What a PASS means |
|---|---|
| 1 ORIGINAL | The locked copy never changed, and matches what you just copied in. |
| 2 REPLAY | Your original plus the recorded additions equals the edited files exactly. |
| 3 PRESERVED | Every character of the original source is still there, in order. Figures are identical files. |
| 4 LIVE | Nothing original was commented out or switched off. |
| 5 PDF | The two PDFs have the same words in the same order and the same images. |

All five must pass. The check may also list REVIEW items: places where added
code could, in principle, disable something. Claude will show you each one
with the reason it was added; read them before sending anything on.

If a check fails, do not send the results to the student. Ask Claude what
failed and why.

## Step 5: Send the student the results

Everything for the student is in `cases/smith-2026/deliverables/`:

| File | What it is |
|---|---|
| `README-FIRST.md` | Where the student starts. |
| `STUDENT-REVIEW.md` | Every addition, one by one, for the student to approve or correct. Written for someone new to accessibility, working alone. |
| `CHANGES.md` | The complete record of additions, with the text before and after. If the accessible PDF is built differently from the student's own (for example with LuaLaTeX), it opens with how the student can build it themselves. |
| `CONTENT-LEVEL-ISSUES.md` | Problems found and deliberately not fixed, because fixing them would change approved content. |
| `VERIFICATION.md` | How we know nothing else changed, and how the student can check it. |
| `FINAL-CHECK.md` | The results of step 4. |
| `SOURCE-DIFF.txt` | A plain line-by-line comparison of every LaTeX file, original against accessible. |
| `REQUIREMENTS.md` | The report from step 2. |
| `...-accessible.pdf` | The accessible PDF. |
| `...-source-accessible.zip` | The LaTeX source with the additions. |

Skim `README-FIRST.md` and `CONTENT-LEVEL-ISSUES.md` yourself before sending.
The second one may lead to a conversation between you, the student and the
Graduate School about whether any figure should be revised; this process does
not settle that.

**The figure descriptions are the one thing the committee never saw.** They
are new wording, written by Claude from each figure, its caption and the
surrounding text. The student must read and approve every one. Please make
sure they know that.

## What this process will not do

- Change wording, numbers, captions, figures, fonts, margins or layout on its
  own initiative.
- Fix problems that live inside a figure (color-only distinctions, low
  contrast, text pasted as an image). It reports them.
- Certify legal compliance. It reports what was checked against WCAG 2.1 AA
  and how, and says plainly what still needs an independent validator or a
  person using a screen reader. `VERIFICATION.md` tells the student how to
  run those free checks.
- Work from a PDF without the LaTeX source.

## If it stops

| What you see | What it means | What to do |
|---|---|---|
| "approved/ and working/ must start out identical" | The two copies differ | Copy the files again so both folders match, then seal |
| The untouched source will not compile | A file is missing, or the student used a different TeX setup | Ask the student for the missing file, or how they compiled it |
| "Our build does not match the approved PDF" | Your TeX version lays out the document slightly differently from the student's | Claude explains the difference. Decide whether to proceed or have the student compile on their own machine |
| A question about a package, fonts or a moved page break | A fix would be visible | Choose from the options given. "Report it, do not change it" is always acceptable |
| The ledger check fails at the start of a session | A file in `working/` was changed outside the process, or a step was cut off midway | Tell Claude to rebuild the working copy from the record. Nothing approved is at risk |
| The session ended mid-chapter | Usage limit or closed window | "Continue smith-2026." |

For anything else, ask Claude: "What happened, and what are my options?"

## Privacy

The dissertation stays on your computer, under `cases/`.

**If you pass this folder on to a colleague, do not zip or copy it by hand.**
A hand copy includes every dissertation under `cases/`. Instead type:

> Make a clean copy of this project to share.

Claude runs `tools/make_share_copy.py`, which writes a zip beside the project
folder with all student work and your machine's settings left out, and lists
what went in. Claude reads the
dissertation in order to work on it, under the data terms of your Claude
account, and is instructed not to send its content to any other outside
service.

When a case is finished and the student has their files, you can delete
`cases/<name>/`.

## More detail

- `SETUP.md`: installing what the process needs, by operating system.
- `README.md`: how the guarantee works, and what is in this folder.
- `.claude/reference/wcag21-aa-dissertation-checklist.md`: every WCAG 2.1 AA
  requirement and how it applies to a dissertation.
