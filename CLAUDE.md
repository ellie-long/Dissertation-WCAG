# Dissertation-WCAG

Make a committee-approved LaTeX dissertation conform to WCAG 2.1 AA while
changing none of its wording and none of its figures. The person in the
session is the faculty lead running the case (an advisor or other faculty
member). The student is not in the session and has no agents.

Start of every session: `python tools/state.py show <case>` and
`python tools/ledger.py verify <case>`. Then follow
`.claude/skills/remediate-dissertation/SKILL.md`.

## The rules that do not bend

1. **`cases/<case>/approved/` is never edited, moved, rebuilt in place or
   "cleaned".** It is the committee's document. Compiles of it run with
   `-output-directory` pointing into `build/`.
2. **`cases/<case>/working/` changes only through `tools/ledger.py apply`.**
   No Edit tool, no sed, no script, no editor on anything under `working/`.
   `ledger.py verify` replays the ledger onto the approved source and compares
   bytes; an unrecorded change fails it. If verify fails, stop, find out why,
   and use `ledger.py rebuild`; never patch around it. `original-recheck/`
   is filled only by the faculty lead, by hand, at the end; never write there.
3. **No approved wording changes. No approved figure changes.** Not a typo,
   not a caption, not a colour in a plot, not a float's position, not a
   reference format. A failure that can only be fixed that way goes in
   `CONTENT-LEVEL-ISSUES.md` and stays unfixed.
4. **Visible changes need the faculty lead.** Ledger entries are `visible: none` unless
   they approved that specific change. Link colours and other styling are
   proposals. A build change that moves a line or page break is a measured
   layout side effect: report it, do not ship it on your own judgment.
5. **Every addition is written as if final and recorded for the student.**
   Alt text, table header markup, language tags, metadata: each one a ledger
   entry with where to find it, why it is there, and what to check.
6. **One chapter at a time, in order, serially.** Mark each stage `started`
   before it runs and `done` after its output is on disk
   (`tools/state.py set`). Commit the case repository at every chapter
   checkpoint. A session can be cut off at any time; nothing may live only in
   context.
7. **Student work is private.** `cases/` is gitignored here; each case is its
   own local repository with no remote. Never push, upload, or paste a
   dissertation's content into an outside service. Do not use web tools on
   student text.
8. **Never certify what was not verified.** Say what was checked, how, and
   what still needs veraPDF, PAC, Acrobat or a person with a screen reader.

## Token discipline

- The orchestrating session does not read chapter sources or whole PDFs. It
  runs tools, spawns one agent at a time, and reads each agent's summary
  block.
- Text first. A rendered page read as an image costs about ten times the same
  page as text. Image-read a figure only to describe it or to judge colour;
  crop to the figure.
- Agents write their report file early and append as they go, so a forced
  stop leaves usable output.
- If a stage fails twice, stop and report; do not loop.

## Machine and toolchain

Machine-specific facts (which Python, where the TeX binaries are) live in
`CLAUDE.local.md`, which is not shared. If it does not exist, run
`python tools/check_setup.py` (try `python3`, then `py`, if `python` is not
found), follow `SETUP.md`, and write what you learn there, starting with a
line `Machine: <computer name>, <user>`. If it exists but names a path that
is not on this computer, or a different machine or user, it came along in a
copied folder: ignore it, tell the faculty lead, and write a new one. The
same goes for anything under `cases/` that the faculty lead does not
recognize: do not open it; tell them it is there. Facts that hold everywhere:

- **Do not judge math in a text layer with `pdftotext`.** It drops every
  character above U+FFFF, which is most TeX math. Use `pypdf`, and audit math
  through the MathML (`pdf_tag_audit.py --math` / `--html`).
- Never write LaTeX through a shell heredoc, `echo` or `sed`: backslashes can
  be mangled silently. Write files with the Write tool; ledger specs are JSON
  files.
- TeX logs wrap lines mid-word; strip line ends before grepping for a phrase.
- poppler's `-f`/`-l` page flags go before the file name.
- A PDF open in Acrobat is locked on Windows, and cloud-synced folders
  (OneDrive, Dropbox) briefly lock files they are uploading. Retry a failed
  move or delete once before treating it as an error.
- Tagging support moves with every LaTeX release. Record the TeX
  distribution and its date in each case's `BUILD.md`.
- Ask before installing anything.

## Where things are

- `.claude/reference/wcag21-aa-dissertation-checklist.md`: all 50 criteria
  mapped to a dissertation PDF, and the fix classes.
- `.claude/reference/tagging-lessons.md`: what the earlier tagging work proved,
  and what is unproven for a dissertation.
- `.claude/reference/ada-title-ii-web-rule.{pdf,txt}`: the DOJ rule. Grep
  the `.txt`; never read it through.
- `.claude/reference/latex-snippets.md`: the preamble code the lessons refer to.
- `.claude/reference/screen-reader-quickstart.md`: for the student packet.
- `tools/`: `check_setup.py`, `case_init.py`, `ledger.py`, `state.py`, `fidelity_check.py`, `final_check.py`, `source_diff.py`,
  `figure_inventory.py`, `pdf_tag_audit.py`, `pdf_text_audit.py`,
  `contrast.py`.
- `templates/`: the student-facing documents.
- `tests/toy-thesis/`: a four-page fixture for trying the pipeline.

## Writing

Student-facing documents assume the reader met WCAG twenty minutes ago and is
anxious about an approved dissertation: plain words, defined terms, exact
locations, no accessibility jargon without a gloss. US spelling. No em-dashes.
