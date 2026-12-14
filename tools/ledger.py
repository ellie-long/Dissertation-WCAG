#!/usr/bin/env python3
"""ledger.py: the ONLY way the working copy of a dissertation is changed.

The promise this project makes to the student and the committee is

    approved source  +  the listed changes  =  remediated source,  byte for byte.

That is enforced mechanically, not by anyone's care. Every change is made by
`apply`, which edits the working copy and records the edit in changes.json in
the same step. `verify` then replays changes.json onto a fresh copy of the
approved source and compares the result with the working copy. Anything that
was changed without being recorded makes the replay differ, and verify fails.

Because the working copy can always be regenerated from approved + ledger
(`rebuild`), an agent that is stopped halfway through cannot corrupt a case.

    python tools/ledger.py apply   <case> spec.json     one change (see SPEC)
    python tools/ledger.py verify  <case>               replay and compare; exit 1 on any difference
    python tools/ledger.py rebuild <case>               regenerate working/ from approved/ + ledger
    python tools/ledger.py render  <case>               write deliverables/CHANGES.md
    python tools/ledger.py status  <case>               counts by chapter and kind
    python tools/ledger.py revert  <case> C-0012        undo one entry (only if nothing later touches its text)
    python tools/ledger.py amend   <case> notes.json    reword the notes of live entries; the change itself is untouched

amend takes {"reason": "...", "entries": {"C-0012": {"why": "...", "student_check": "...", "where": "..."}}}
(any of the three fields). It can only change those three text fields, keeps
the entry's id, and keeps the earlier wording in the entry's "note_history".

SPEC (write it with the Write tool as a JSON file; never pass LaTeX on a shell
command line, backslashes get mangled):

    {
      "kind":     "edit" | "new-file" | "build-setting",
      "category": "metadata" | "tagging" | "alt-text" | "table-structure" |
                  "language" | "link" | "math" | "heading-structure" |
                  "reading-order" | "build" | "other",
      "chapter":  "00" for front matter and preamble, else "01", "02", ...
      "file":     path relative to working/            (edit, new-file)
      "old":      exact text now in the file, must occur exactly once   (edit)
      "new":      the replacement text                                  (edit)
      "content":  the whole file's text                                 (new-file)
      "setting":  what changes outside the source, e.g. the compile command (build-setting)
      "sc":       WCAG success criteria, e.g. "1.1.1"
      "why":      one or two plain sentences a student new to WCAG can follow
      "where":    how the student finds it: "Figure 3.4", "Table 2.1", "preamble"
      "visible":  "none" | "layout" | "style"   (what a sighted reader could notice)
      "student_check": what the student should confirm, in one sentence
      "agent":    who made the change
    }

To insert text, put an anchor (the line before or after) in both "old" and
"new". "old" may not be empty. Entries with visible != "none" are allowed in
the ledger but must have been approved by the faculty lead first; see CLAUDE.md.
"""
import argparse
import filecmp
import hashlib
import json
import os
import shutil
import stat
import sys
import tempfile
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Files a TeX run may leave beside the sources. They are ignored when the
# working copy is compared with the replay. Everything else must match.
AUX_SUFFIXES = {
    ".aux", ".log", ".toc", ".lof", ".lot", ".out", ".bbl", ".blg", ".bcf",
    ".run.xml", ".fls", ".fdb_latexmk", ".synctex.gz", ".synctex", ".nav",
    ".snm", ".idx", ".ind", ".ilg", ".glo", ".gls", ".glg", ".acn", ".acr",
    ".alg", ".loa", ".lol", ".xdv", ".upa", ".upb", ".tdo",
}
AUX_NAME_ENDINGS = ("-luamml-mathml.html", "-mathml.html", ".synctex.gz", ".run.xml")
REQUIRED = ("kind", "category", "chapter", "sc", "why", "where", "visible", "student_check", "agent")


def case_dir(name: str) -> Path:
    c = ROOT / "cases" / name
    if not (c / "changes.json").exists():
        sys.exit(f"ledger: no case at {c} (run tools/case_init.py first)")
    return c


def load(case: Path) -> dict:
    return json.loads((case / "changes.json").read_text(encoding="utf-8"))


def save(case: Path, ledger: dict) -> None:
    tmp = case / "changes.json.tmp"
    tmp.write_text(json.dumps(ledger, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, case / "changes.json")


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def is_aux(rel: str) -> bool:
    low = rel.lower()
    return low.endswith(AUX_NAME_ENDINGS) or Path(low).suffix in AUX_SUFFIXES


def encode_like(text: str, raw: bytes) -> bytes:
    """Encode spec text the way the target file is encoded, with its line endings."""
    text = text.replace("\r\n", "\n")
    if b"\r\n" in raw:
        text = text.replace("\n", "\r\n")
    try:
        raw.decode("utf-8")
        return text.encode("utf-8")
    except UnicodeDecodeError:
        return text.encode("latin-1")


def apply_edit(root: Path, entry: dict, strict: bool = True) -> None:
    """Apply one ledger entry to the tree at root. Raises ValueError if it cannot."""
    kind = entry["kind"]
    if kind == "build-setting":
        return
    target = root / entry["file"]
    if kind == "new-file":
        if target.exists() and strict:
            raise ValueError(f"{entry['file']} already exists; a new-file entry may not overwrite")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(entry["_content_bytes"])
        return
    if kind != "edit":
        raise ValueError(f"unknown kind {kind!r}")
    if not target.is_file():
        raise ValueError(f"{entry['file']} does not exist")
    raw = target.read_bytes()
    old = encode_like(entry["old"], raw)
    new = encode_like(entry["new"], raw)
    if not old:
        raise ValueError("'old' is empty; include an anchor line in both old and new")
    n = raw.count(old)
    if n != 1:
        raise ValueError(f"'old' occurs {n} times in {entry['file']}; it must occur exactly once "
                         "(add surrounding text until it is unique)")
    if target.exists() and not os.access(target, os.W_OK):
        os.chmod(target, stat.S_IWRITE | stat.S_IREAD)
    target.write_bytes(raw.replace(old, new, 1))


def attach_content(case: Path, entry: dict) -> None:
    if entry["kind"] == "new-file":
        entry["_content_bytes"] = (case / "ledger-files" / entry["id"] / "content").read_bytes()


def check_manifest(case: Path) -> list:
    problems = []
    approved = case / "approved"
    listed = {}
    for line in (case / "MANIFEST.sha256").read_text(encoding="utf-8").splitlines():
        if line.strip():
            digest, rel = line.split("  ", 1)
            listed[rel] = digest
    present = {p.relative_to(approved).as_posix() for p in approved.rglob("*") if p.is_file()}
    for rel in sorted(set(listed) - present):
        problems.append(f"approved/{rel}: MISSING (listed in the manifest)")
    for rel in sorted(present - set(listed)):
        problems.append(f"approved/{rel}: EXTRA file not in the manifest")
    for rel in sorted(set(listed) & present):
        if sha256_bytes((approved / rel).read_bytes()) != listed[rel]:
            problems.append(f"approved/{rel}: CONTENT CHANGED since intake")
    return problems


def replay(case: Path, dest: Path, ledger: dict, source: Path = None) -> None:
    shutil.copytree(source or (case / "approved"), dest)
    for p in dest.rglob("*"):
        if p.is_file():
            os.chmod(p, stat.S_IWRITE | stat.S_IREAD)
    for entry in ledger["entries"]:
        e = dict(entry)
        attach_content(case, e)
        try:
            apply_edit(dest, e)
        except ValueError as err:
            raise ValueError(f"{entry['id']}: {err}")


def compare_trees(expected: Path, actual: Path) -> list:
    problems = []
    exp = {p.relative_to(expected).as_posix() for p in expected.rglob("*") if p.is_file()}
    act = {p.relative_to(actual).as_posix() for p in actual.rglob("*") if p.is_file()}
    for rel in sorted(exp - act):
        problems.append(f"working/{rel}: MISSING (deleted without a ledger entry)")
    for rel in sorted(act - exp):
        if not is_aux(rel):
            problems.append(f"working/{rel}: UNLISTED FILE (not in approved, not added by the ledger)")
    for rel in sorted(exp & act):
        if not filecmp.cmp(expected / rel, actual / rel, shallow=False):
            problems.append(f"working/{rel}: DIFFERS from approved + ledger (an unrecorded change)")
    return problems


# ---------------------------------------------------------------- commands

def cmd_apply(a):
    case = case_dir(a.case)
    spec = json.loads(Path(a.spec).read_text(encoding="utf-8"))
    missing = [k for k in REQUIRED if not str(spec.get(k, "")).strip()]
    if missing:
        sys.exit(f"ledger apply: spec is missing {missing}")
    if spec["visible"] not in ("none", "layout", "style"):
        sys.exit("ledger apply: visible must be none, layout or style")
    if spec["kind"] in ("edit", "new-file") and not spec.get("file"):
        sys.exit("ledger apply: 'file' is required")
    rel = spec.get("file", "")
    if rel and (Path(rel).is_absolute() or ".." in Path(rel).parts):
        sys.exit("ledger apply: 'file' must be a relative path inside working/")

    ledger = load(case)
    # A number is never handed out twice: reverted entries keep theirs for good, so
    # "C-0019" always means one change, in reports written before and after a revert.
    used = [int(e["id"][2:]) for e in ledger["entries"] + ledger.get("reverted", [])
            if str(e.get("id", "")).startswith("C-") and str(e["id"])[2:].isdigit()]
    entry = {"id": f"C-{max(used, default=0) + 1:04d}"}
    for k in ("kind", "category", "chapter", "file", "old", "new", "setting", "sc", "why",
              "where", "visible", "student_check", "agent"):
        if k in spec:
            entry[k] = spec[k]
    entry["time"] = datetime.now().isoformat(timespec="seconds")

    work = dict(entry)
    if entry["kind"] == "new-file":
        content = spec.get("content")
        if content is None:
            sys.exit("ledger apply: new-file needs 'content'")
        data = content.replace("\r\n", "\n").encode("utf-8")
        store = case / "ledger-files" / entry["id"]
        store.mkdir(parents=True, exist_ok=True)
        (store / "content").write_bytes(data)
        entry["sha256"] = sha256_bytes(data)
        work["_content_bytes"] = data
    try:
        apply_edit(case / "working", work)
    except ValueError as err:
        sys.exit(f"ledger apply: NOT applied, nothing recorded: {err}")
    ledger["entries"].append(entry)
    save(case, ledger)
    print(f"{entry['id']} applied and recorded ({entry['category']}, chapter {entry['chapter']}, "
          f"visible={entry['visible']})")


def cmd_verify(a):
    case = case_dir(a.case)
    ledger = load(case)
    problems = check_manifest(case)
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / "replay"
        try:
            replay(case, dest, ledger)
            problems += compare_trees(dest, case / "working")
        except ValueError as err:
            problems.append(f"REPLAY FAILED: {err}")
    n = len(ledger["entries"])
    vis = Counter(e["visible"] for e in ledger["entries"])
    print(f"ledger   : {n} entries (visible: none={vis['none']}, layout={vis['layout']}, style={vis['style']})")
    if problems:
        print(f"VERDICT  : FAIL, {len(problems)} problem(s)")
        for p in problems:
            print("  " + p)
        sys.exit(1)
    print("approved : untouched (matches MANIFEST.sha256)")
    print("working  : equals approved + ledger, byte for byte")
    print("VERDICT  : PASS")


def cmd_rebuild(a):
    case = case_dir(a.case)
    ledger = load(case)
    working = case / "working"
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / "replay"
        replay(case, dest, ledger)
        if working.exists():
            bak = case / f"working.bak-{datetime.now():%Y%m%d-%H%M%S}"
            shutil.move(str(working), str(bak))
            print(f"old working copy kept at {bak.name}")
        shutil.copytree(dest, working)
    print(f"working/ regenerated from approved/ + {len(ledger['entries'])} ledger entries")


def cmd_revert(a):
    case = case_dir(a.case)
    ledger = load(case)
    idx = next((i for i, e in enumerate(ledger["entries"]) if e["id"] == a.entry), None)
    if idx is None:
        sys.exit(f"ledger revert: no entry {a.entry}")
    trial = dict(ledger, entries=ledger["entries"][:idx] + ledger["entries"][idx + 1:])
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / "replay"
        try:
            replay(case, dest, trial)
        except ValueError as err:
            sys.exit(f"ledger revert: a later entry depends on {a.entry}; revert that one first ({err})")
        working = case / "working"
        bak = case / f"working.bak-{datetime.now():%Y%m%d-%H%M%S}"
        shutil.move(str(working), str(bak))
        shutil.copytree(dest, working)
    removed = ledger["entries"][idx]
    ledger.setdefault("reverted", []).append(dict(removed, reverted=datetime.now().isoformat(timespec="seconds"),
                                                  reason=a.reason))
    ledger["entries"] = trial["entries"]
    save(case, ledger)
    print(f"{a.entry} reverted; working/ regenerated; the old copy is {bak.name}")


def cmd_amend(a):
    """Reword the notes for the student on live entries. Never touches working/."""
    case = case_dir(a.case)
    ledger = load(case)
    spec = json.loads(Path(a.spec).read_text(encoding="utf-8"))
    by_id = {e["id"]: e for e in ledger["entries"]}
    allowed = {"why", "student_check", "where"}
    for eid, fields in spec["entries"].items():
        if eid not in by_id:
            sys.exit(f"ledger amend: no live entry {eid}")
        if set(fields) - allowed:
            sys.exit(f"ledger amend: {eid}: only {sorted(allowed)} can be amended")
    n = 0
    for eid, fields in spec["entries"].items():
        e = by_id[eid]
        for k, v in fields.items():
            if e.get(k) == v:
                continue
            e.setdefault("note_history", []).append(
                {"field": k, "was": e.get(k, ""), "at": f"{datetime.now():%Y-%m-%d %H:%M}",
                 "reason": spec.get("reason", "")})
            e[k] = v
            n += 1
    save(case, ledger)
    print(f"amended {n} note field(s) in {len(spec['entries'])} entr(ies); working/ not touched")


def cmd_status(a):
    case = case_dir(a.case)
    ledger = load(case)
    by = Counter((e["chapter"], e["category"]) for e in ledger["entries"])
    print(f"{len(ledger['entries'])} entries")
    for (ch, cat), n in sorted(by.items()):
        print(f"  chapter {ch}  {cat:<18} {n}")


def md_block(text: str) -> str:
    return "\n".join("    " + line for line in text.replace("\r\n", "\n").split("\n"))


def cmd_render(a):
    case = case_dir(a.case)
    ledger = load(case)
    out = [f"# Every change made to the dissertation source: {ledger['case']}", "",
           "This list is complete. A program replays these changes onto the approved",
           "source and checks that the result is identical, byte for byte, to the",
           "remediated source. A change that is not on this list cannot be in the files.", "",
           f"Entries: {len(ledger['entries'])}. Generated {datetime.now():%Y-%m-%d %H:%M}.", ""]
    # A case may carry a note for the top of the list (for example, how to
    # build the remediated source). It lives outside deliverables/ so that
    # re-rendering never loses it.
    note = case / "CHANGES-NOTE.md"
    if note.exists():
        out += [note.read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n"), ""]
    out += ["The entries are grouped by the stage of the work in which each was recorded.",
            "A stage number is not a chapter number of the dissertation, and an entry",
            "recorded in a stage can apply to the whole document. Each entry says where",
            "it applies.", ""]
    chapters = sorted({e["chapter"] for e in ledger["entries"]})
    for ch in chapters:
        head = {"00": "## Recorded first: preamble, front matter and whole-document settings",
                "ZZ": "## Recorded in the closing pass"}.get(ch, f"## Recorded in work stage {ch}")
        out += [head, ""]
        for e in (x for x in ledger["entries"] if x["chapter"] == ch):
            out += [f"### {e['id']}: {e['where']}", "",
                    f"- Kind: {e['category']} (WCAG {e['sc']})",
                    f"- Visible effect on the page: {e['visible']}",
                    f"- Why: {e['why']}",
                    f"- What to check: {e['student_check']}"]
            if e["kind"] == "edit":
                out += [f"- File: `{e['file']}`", "", "Before:", "", md_block(e["old"]), "",
                        "After:", "", md_block(e["new"]), ""]
            elif e["kind"] == "new-file":
                out += [f"- New file: `{e['file']}` (sha256 `{e['sha256'][:16]}...`), full text in "
                        f"`ledger-files/{e['id']}/content`", ""]
            else:
                out += [f"- Setting: {e.get('setting', '')}", ""]
    if ledger.get("reverted"):
        out += ["## Changes that were made and then withdrawn", "",
                "These are earlier versions of the additions listed above, replaced as the",
                "work went on. None of them is in your files: the replay described at the",
                "top of this list would fail if one were. There is nothing here for you to",
                "check. The reasons are our working notes and use our own labels. Early in",
                "the work a withdrawn entry's number could be given out again, so a few",
                "numbers appear more than once.", ""]
        for e in ledger["reverted"]:
            reason = e.get("reason", "") or "replaced by a later version of the same file"
            out += [f"- {e['id']} ({e['where']}): {reason}"]
    dest = case / "deliverables" / "CHANGES.md"
    dest.parent.mkdir(exist_ok=True)
    dest.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"wrote {dest}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("apply"); p.add_argument("case"); p.add_argument("spec"); p.set_defaults(f=cmd_apply)
    p = sub.add_parser("amend"); p.add_argument("case"); p.add_argument("spec"); p.set_defaults(f=cmd_amend)
    for name, fn in (("verify", cmd_verify), ("rebuild", cmd_rebuild), ("render", cmd_render), ("status", cmd_status)):
        p = sub.add_parser(name); p.add_argument("case"); p.set_defaults(f=fn)
    p = sub.add_parser("revert"); p.add_argument("case"); p.add_argument("entry")
    p.add_argument("--reason", default=""); p.set_defaults(f=cmd_revert)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
