"""Stub stages of one quiet-Sun day, shared by every framework prototype.

Each stage only sleeps and writes small files. Two things are built in so the
frameworks can be compared on what matters to us:

- Pair 069-070 runs out of memory on its first try ("KilledWorker" in its log).
  The fix library (fixes.yaml, entry F2) says: retry once with twice the memory.
  With the memory doubled it succeeds.
- Pair 093-094 fails with a message no library entry knows ("Segmentation
  fault"). A new problem: it must NOT be retried, and the rest of the day
  (other pairs, figures, activity, clean-up) must still run.

Every stage appends one line to the timeline file ($WF_TIMELINE) so the runs
of all frameworks can be drawn the same way (make_figures.py).
"""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
FIXES = yaml.safe_load((HERE / "fixes.yaml").read_text())
SLEEP = float(os.environ.get("WF_SLEEP", "1"))     # seconds per P-AIRCARS run (stub)
OOM_PAIR, NEW_PROBLEM_PAIR = "069-070", "093-094"


class StageFailed(RuntimeError):
    """A stage failed; .log is what it left behind (read by the fix library)."""

    def __init__(self, log: str):
        super().__init__(log)
        self.log = log


def work_dir(day: str) -> Path:
    d = Path(os.environ.get("WF_WORK", "/tmp/wf-work")) / day
    (d / "state").mkdir(parents=True, exist_ok=True)
    return d


def _record(day, stage, key, attempt, t0, outcome, framework=None):
    tl = os.environ.get("WF_TIMELINE")
    if not tl:
        return
    rec = {"framework": framework or os.environ.get("WF_FRAMEWORK", "?"), "day": day, "stage": stage,
           "key": key, "attempt": attempt, "start": t0, "end": time.time(), "outcome": outcome,
           "pid": os.getpid()}
    with open(tl, "a") as f:          # one short line per write: appends do not interleave
        f.write(json.dumps(rec) + "\n")


def _run(day, stage, key, attempt, seconds, body=None):
    t0 = time.time()
    try:
        time.sleep(seconds)
        out = body() if body else None
    except StageFailed:
        _record(day, stage, key, attempt, t0, "fail")
        raise
    _record(day, stage, key, attempt, t0, "ok")
    (work_dir(day) / "state" / f"{stage}{'@' + key if key else ''}.ok").write_text(time.ctime())
    return out


# ------------------------------------------------------------------ data stages

def locate(day: str) -> str:
    return _run(day, "locate", "", 1, 0.2, lambda: "nas")


def extract(day: str) -> str:
    return _run(day, "extract", "", 1, 0.4, lambda: str(work_dir(day) / "raw"))


def derive(day: str) -> list[str]:
    """Writes derive.json with the channel pairs found in the data (only known now)."""
    def body():
        pairs = ["057-058", OOM_PAIR, "081-082", NEW_PROBLEM_PAIR]
        (work_dir(day) / "derive.json").write_text(json.dumps({"pairs": pairs}))
        return pairs
    return _run(day, "derive", "", 1, 0.3, body)


# ------------------------------------------------------------------ processing

def pc_run(day: str, pair: str, attempt: int = 1, mem_gb: int = 4) -> str:
    def body():
        if pair == OOM_PAIR and mem_gb < 8:
            raise StageFailed("distributed.scheduler - ERROR - KilledWorker: flagging worker exceeded memory")
        if pair == NEW_PROBLEM_PAIR:
            raise StageFailed("Segmentation fault (core dumped) in wsclean")
        return f"{day}/{pair}: images"
    return _run(day, "pc_run", pair, attempt, SLEEP, body)


def qa(day: str, pair: str) -> str:
    return _run(day, "qa", pair, 1, 0.2, lambda: "ok")


def figs(day: str, states: dict) -> str:
    return _run(day, "figs", "", 1, 0.3, lambda: json.dumps(states))


def activity(day: str) -> str:
    return _run(day, "activity", "", 1, 0.2, lambda: "quiet")


def cleanup(day: str) -> str:
    return _run(day, "cleanup", "", 1, 0.1, lambda: "removed raw/")


# ------------------------------------------------------------------ fix library

def fix_decision(log: str, applied: dict | None = None) -> dict:
    """Same rule as scripts/calculon/qs/fixes.py: retry only if a library entry with
    action retry/more matches and its limit is not used up; unknown failure = no retry."""
    applied = dict(applied or {})
    hits = [e for e in FIXES if any(re.search(p, log) for p in (e.get("symptom") or {}).get("log", []))]
    for e in hits:
        if e.get("action") in ("retry", "more") and applied.get(e["id"], 0) < e.get("limit", 1):
            applied[e["id"]] = applied.get(e["id"], 0) + 1
            return {"retry": True, "entry": e["id"], "more": e.get("more") or {}, "applied": applied}
    return {"retry": False, "entry": hits[0]["id"] if hits else None, "new_problem": not hits, "applied": applied}
