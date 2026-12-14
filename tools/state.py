#!/usr/bin/env python3
"""state.py: the checkpoint file for a case. Read it first in every session.

Work runs one chapter at a time, in order, and each chapter runs a fixed list
of stages. A session can be cut off at any moment (token limit, closed laptop),
so every stage is marked `started` before it runs and `done` only after its
output file is on disk. On pickup, anything left at `started` was interrupted:
check its output, run `ledger.py verify`, and redo only that stage.

    python tools/state.py show  <case>
    python tools/state.py next  <case>                       the one thing to do next
    python tools/state.py chapters <case> 00:front-matter 01:introduction 02:theory ...
    python tools/state.py set   <case> <chapter> <stage> started|done|failed|skipped [--note "..."]

Chapter "00" is the preamble, front matter and whole-document settings.
Chapter "ZZ" is the closing whole-document pass.
"""
import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Stage lists. Order is the order of execution.
STAGES_00 = ["baseline-build", "document-audit", "requirements-report", "faculty-gate",
             "tagging-route", "preamble", "fidelity"]
STAGES_CH = ["audit", "structure", "alt-text", "build", "fidelity", "checkpoint"]
STAGES_ZZ = ["full-build", "final-audit", "final-fidelity", "content-level-report",
             "student-packet", "cold-read", "original-recheck"]


def path(case):
    p = ROOT / "cases" / case / "state.json"
    if not p.exists():
        sys.exit(f"state: no case at {p.parent}")
    return p


def load(case):
    return json.loads(path(case).read_text(encoding="utf-8"))


def save(case, st):
    p = path(case)
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(st, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, p)


def stages_for(ch):
    return STAGES_00 if ch == "00" else STAGES_ZZ if ch == "ZZ" else STAGES_CH


def order(st):
    ids = [c["id"] for c in st["chapters"]]
    mid = [i for i in ids if i not in ("00", "ZZ")]
    return ["00"] + mid + ["ZZ"]


def find_next(st):
    for ch in order(st):
        for stage in stages_for(ch):
            s = st["stages"].get(ch, {}).get(stage, {}).get("status", "pending")
            if s in ("pending", "started", "failed"):
                return ch, stage, s
    return None


def cmd_show(a):
    st = load(a.case)
    names = {c["id"]: c["name"] for c in st["chapters"]}
    names.setdefault("00", "preamble and front matter")
    names.setdefault("ZZ", "closing whole-document pass")
    if not st["chapters"]:
        print("chapters not yet listed (run: state.py chapters <case> 01:name 02:name ...)")
    for ch in order(st):
        print(f"[{ch}] {names.get(ch, '')}")
        for stage in stages_for(ch):
            rec = st["stages"].get(ch, {}).get(stage, {})
            note = f"   {rec['note']}" if rec.get("note") else ""
            print(f"    {stage:<22} {rec.get('status', 'pending'):<8} {rec.get('time', '')}{note}")
    nxt = find_next(st)
    print("\nNEXT: " + (f"chapter {nxt[0]}, stage {nxt[1]} (currently {nxt[2]})" if nxt else "nothing; the case is complete"))


def cmd_next(a):
    nxt = find_next(load(a.case))
    if not nxt:
        print("complete")
        return
    ch, stage, s = nxt
    print(f"chapter {ch}  stage {stage}  status {s}")
    if s == "started":
        print("This stage was interrupted. Run `ledger.py verify`, look at what it left in "
              "reports/, and redo this stage only.")


def cmd_chapters(a):
    st = load(a.case)
    chapters = []
    for item in a.items:
        cid, _, name = item.partition(":")
        if cid in ("00", "ZZ"):
            continue
        chapters.append({"id": cid, "name": name})
    st["chapters"] = chapters
    save(a.case, st)
    print(f"{len(chapters)} chapters recorded")


def cmd_set(a):
    st = load(a.case)
    if a.stage not in stages_for(a.chapter):
        sys.exit(f"state: chapter {a.chapter} has stages {stages_for(a.chapter)}")
    now = datetime.now().isoformat(timespec="seconds")
    rec = {"status": a.status, "time": now}
    if a.note:
        rec["note"] = a.note
    st["stages"].setdefault(a.chapter, {})[a.stage] = rec
    st["log"].append({"time": now, "chapter": a.chapter, "stage": a.stage, "status": a.status,
                      "note": a.note or ""})
    save(a.case, st)
    print(f"chapter {a.chapter} / {a.stage}: {a.status}")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("show", cmd_show), ("next", cmd_next)):
        p = sub.add_parser(name); p.add_argument("case"); p.set_defaults(f=fn)
    p = sub.add_parser("chapters"); p.add_argument("case"); p.add_argument("items", nargs="+")
    p.set_defaults(f=cmd_chapters)
    p = sub.add_parser("set"); p.add_argument("case"); p.add_argument("chapter"); p.add_argument("stage")
    p.add_argument("status", choices=["started", "done", "failed", "skipped", "pending"])
    p.add_argument("--note", default=""); p.set_defaults(f=cmd_set)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
