#!/usr/bin/env python3
"""Copy the quiet-Sun controller's products from calculon to data/qs/ (laptop).

    python scripts/qs_pull.py [OBSID ...]

Copies ~/qs/status.json, active_handoff.csv and, for every observation in processing or done (or the
ones named): figs/, qa/ (test results), metrics.json, provenance.json,
derive.json, activity.json, state/ (and the calibrator's state/) and the P-AIRCARS cubes. Nothing large (no visibilities).
Then run scripts/qs_compare.py and scripts/quiet_sun_site.py.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DEST = REPO / "data" / "qs"
HOST = "calculon"


def rsync(src: str, dst: Path, *extra: str) -> None:
    dst.mkdir(parents=True, exist_ok=True)
    subprocess.run(["rsync", "-a", "--prune-empty-dirs", *extra, f"{HOST}:{src}", str(dst) + "/"], check=False)


def main() -> int:
    DEST.mkdir(parents=True, exist_ok=True)
    rsync("qs/status.json", DEST)
    status = json.loads((DEST / "status.json").read_text())
    ids = sys.argv[1:] or [o for o, r in status["days"].items() if r.get("phase") in ("processing", "done")]
    user = subprocess.run(["ssh", HOST, "echo $USER"], capture_output=True, text=True).stdout.strip()
    v = status["recipe"]
    # active days handed to the active-Sun pipeline (rewritten by every controller tick)
    rsync(f"/scratch/{user}/qs/active_handoff.csv", DEST)
    sys.path.insert(0, str(REPO / "scripts" / "calculon"))
    from qs.common import load_catalogue
    cals = {d.obsid: d.cal for d in load_catalogue()}
    for o in ids:
        d = DEST / o
        root = f"/scratch/{user}/qs/{o}/"
        rsync(root, d, "--include=figs/***", "--include=qa/", "--include=qa/*/", "--include=qa/*/qa.json",
              "--include=qa/*/qa.md", "--include=metrics.json", "--include=provenance.json",
              "--include=derive.json", "--include=activity.json", "--include=state/***", "--exclude=*")
        # the calibrator's data stages, for the stage graph on the day page (qs_stage_graph.py)
        cal = cals.get(o)
        if cal:
            rsync(f"/scratch/{user}/qs/{cal}/state/", DEST / str(cal) / "state")
        rsync(f"/scratch/{user}/overnight/analysis/qs{v}_{o}_ch*.npz", d / "paircars")
        print(f"pulled {o}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
