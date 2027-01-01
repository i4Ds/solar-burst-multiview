"""Run the tests again on finished, cleaned-up days (1 Jan 2027, leakage table test S06).

    python -m qs.qa_refresh <root> <out> [--apply] <obsid> [<obsid> ...]

Every test runs with the installed code. After the clean-up some tests have nothing to read
(visibilities, work folders): where a test gives only skip or error now, the
earlier rows stay, with the date they were measured (`measured`). Nothing of the
runs is changed. Without --apply the merged results go to <out>/<obsid>/<pair>.json only.
With --apply they also replace qa/<pair>/qa.json (the earlier file is kept as
qa.json.before_<date>) and the verdict, metrics and state marker of the pair follow.
Summary: <out>/summary.json.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import time
from collections import Counter
from functools import cached_property
from pathlib import Path

from qs.common import State, read_json, recipe, write_json
from qs.steps import BIN, P, day_of, leakage_marks, pc_tag, qa_verdict

os.environ.setdefault("QA_CONFIGS", str(BIN / "configs" / "qa"))
from solarburst.qa.core import run_tests  # noqa: E402
from solarburst.qa.run import Run, load_limits  # noqa: E402



def _empty(r: dict) -> bool:
    """The test could not run. A skip that names a channel is a judgement (S04: P-AIRCARS did
    not solve the polarisation there) and replaces the earlier result."""
    return r["status"] == "error" or (r["status"] == "skip" and not r.get("where"))


class CleanedRun(Run):
    """A run whose command line was deleted with its work folder: the options the tests
    read, from the recipe and derive.json."""

    @cached_property
    def command(self) -> list[str]:
        try:
            return Run.command.func(self)
        except FileNotFoundError:
            return self.fallback


def merge(old: list[dict], new: list[dict], when: str) -> list[dict]:
    """New rows per test; the old ones where the test can no longer run."""
    byid = lambda rows, t: [r for r in rows if r["id"] == t]   # noqa: E731
    out = []
    for t in dict.fromkeys([r["id"] for r in new] + [r["id"] for r in old]):
        n, o = byid(new, t), byid(old, t)
        if o and all(_empty(r) for r in n):
            out += [{"measured": when, **r} for r in o]
        else:
            out += n
    return out


def one(root: Path, out: Path, obsid: str, pair: str, apply: bool) -> dict:
    tag = pc_tag(obsid, pair, "self")
    day, d = day_of(obsid), read_json(root / obsid / "derive.json")
    run = CleanedRun(tag, P)
    run.fallback = ["run-mwa-paircars", str(P / "data" / tag), "--target_metafits",
                    str(root / obsid / "raw" / f"{obsid}.metafits"),
                    *(["--cal_metafits", str(root / day.cal / "raw" / f"{day.cal}.metafits"),
                       "--cal_datadir", str(P / "data" / tag / "cal")] if day.cal else []),
                    "--timerange", d["pairs"][pair]["trange"], *recipe()["paircars"]["options"].split()]
    f = root / obsid / "qa" / pair / "qa.json"
    old = read_json(f)
    when = time.strftime("%Y-%m-%d", time.localtime(f.stat().st_mtime))
    new = run_tests(run, load_limits())
    rows = json.loads(json.dumps(merge(old["results"], new, when), default=str))
    write_json(out / obsid / f"{pair}.json", {"run": old["run"], "results": rows})
    bad = lambda rs: dict(Counter(r["id"] for r in rs if r["status"] in ("fail", "error")))   # noqa: E731
    rec = {"before": bad(old["results"]), "after": bad(rows), "marks": leakage_marks(rows),
           "kept": sorted({r["id"] for r in rows if "measured" in r}),
           "S06": [[r["where"], r["status"], r["value"], r["detail"]] for r in rows if r["id"] == "S06"]}
    if apply:
        bak = f.with_name(f"qa.json.before_{time.strftime('%Y%m%d')}")
        if not bak.exists():
            shutil.copy2(f, bak)
        write_json(f, {"run": old["run"], "results": rows})
        rc = qa_verdict(root, obsid, pair, rows)
        State(root, obsid).set(f"pc_qa@{pair}", "poor" if rc else "ok",
                               f"job {os.environ.get('SLURM_JOB_ID', 'local')} qa_refresh")
        rec["verdict"] = "poor" if rc else "good"
    return rec


def main(a: list[str]) -> int:
    apply = "--apply" in a
    root, out, *obs = [x for x in a if x != "--apply"]
    root, out = Path(root), Path(out)
    bad = 0
    for o in obs:
        res = {}
        for pair in read_json(root / o / "derive.json")["pairs"]:
            try:
                res[pair] = one(root, out, o, pair, apply)
            except Exception as e:  # noqa: BLE001  one pair must not stop the others
                res[pair], bad = {"error": f"{type(e).__name__}: {e}"}, bad + 1
            print(o, pair, {k: v for k, v in res[pair].items() if k != "S06"}, flush=True)
        write_json(out / o / "summary.json", res)
    print("QA_REFRESH_OK" if not bad else f"QA_REFRESH_ERRORS {bad}", *obs)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
