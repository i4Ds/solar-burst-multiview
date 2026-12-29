"""Prefect 3 prototype: one day's stage graph with stub tasks.

    prefect server start &                     # needs a server for the shared limit
    prefect gcl create paircars --limit 2      # global concurrency limit, both pipelines
    python flow.py Q1 quiet & python flow.py A1 active

- Fan-out: the pairs come from derive at run time; one pc_run task per pair.
- Retry with remedy: retries=1 with retry_condition_fn, which asks the fix
  library; it writes the larger memory to <state>/pc_run@<pair>.override.json.
- Shared limit: every pc_run holds one slot of the server-side limit "paircars".
- A failed pair does not stop the day: figs/activity/cleanup take allow_failure.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from prefect import flow, task
from prefect.concurrency.sync import concurrency
from prefect.futures import wait
from prefect.utilities.annotations import allow_failure

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import stubs  # noqa: E402

os.environ["WF_FRAMEWORK"] = "prefect"


def _override(day, pair) -> Path:
    return stubs.work_dir(day) / "state" / f"pc_run@{pair}.override.json"


def fix_library(task, task_run, state) -> bool:
    """Prefect asks this before each retry. True = retry."""
    exc = state.result(raise_on_failure=False)
    log = getattr(exc, "log", str(exc))
    day, pair = task_run.name.split("|")[1:3]     # the inputs are not passed here; read the run name
    f = _override(day, pair)
    ov = json.loads(f.read_text()) if f.exists() else {}
    d = stubs.fix_decision(log, ov.get("applied"))
    if d["retry"]:
        ov["mem_factor"] = ov.get("mem_factor", 1) * d["more"].get("mem", 1)
        ov["applied"] = d["applied"]
        f.write_text(json.dumps(ov))
    print(f"fix library for {day} {pair}: {d}")
    return d["retry"]


@task
def locate(day):
    return stubs.locate(day)


@task
def extract(day, _src):
    return stubs.extract(day)


@task
def derive(day, _raw):
    return stubs.derive(day)


@task(retries=1, retry_condition_fn=fix_library, task_run_name="pc_run|{day}|{pair}")
def pc_run(day, pair):
    f = _override(day, pair)
    ov = json.loads(f.read_text()) if f.exists() else {}
    attempt = 1 + sum((ov.get("applied") or {}).values())
    with concurrency("paircars", occupy=1):           # shared by every flow on this server
        return stubs.pc_run(day, pair, attempt=attempt, mem_gb=4 * ov.get("mem_factor", 1))


@task
def qa(day, pair, _run):
    return stubs.qa(day, pair)


@task
def figs(day, results):
    return stubs.figs(day, {p: ("ok" if isinstance(r, str) else "fail") for p, r in results.items()})


@task
def activity(day, _f):
    return stubs.activity(day)


@task
def cleanup(day, _a):
    return stubs.cleanup(day)


@flow(name="qs-day", log_prints=True)
def qs_day(day: str, profile: str = "quiet"):
    src = locate(day)
    raw = extract(day, src)
    pairs = derive(day, raw)
    runs = {p: pc_run.submit(day, p) for p in pairs}
    tests = {p: qa.submit(day, p, runs[p]) for p in pairs}
    wait(list(tests.values()))
    # A pair whose run failed leaves its qa "NotReady" (pending), not failed:
    # t.result() would raise UnfinishedRun, so read the state first.
    results = {p: (t.result() if t.state.is_completed() else None) for p, t in tests.items()}
    f = figs(day, results)
    a = activity(day, allow_failure(f))
    return cleanup(day, a)


if __name__ == "__main__":
    qs_day(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "quiet")
