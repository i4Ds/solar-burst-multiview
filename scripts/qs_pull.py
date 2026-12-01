#!/usr/bin/env python3
"""Copy the quiet-Sun controller's products from calculon to data/qs/ (laptop).

    python scripts/qs_pull.py [OBSID ...]

Copies ~/qs/status.json and, for every observation in processing or done (or the
ones named): figs/, metrics.json, provenance.json, derive.json, the CASA mean maps,
the P-AIRCARS cubes and the Rapthor final images. Nothing large (no visibilities).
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
    for o in ids:
        d = DEST / o
        root = f"/scratch/{user}/qs/{o}/"
        rsync(root, d, "--include=figs/***", "--include=metrics.json", "--include=provenance.json",
              "--include=derive.json", "--include=casa/", "--include=casa/*/", "--include=casa/*/mean_tb.npz",
              "--include=casa/*/flux.json", "--exclude=*")
        rsync(f"/scratch/{user}/overnight/analysis/qs{v}_{o}_ch*.npz", d / "paircars")
        m = json.loads((d / "metrics.json").read_text()) if (d / "metrics.json").exists() else {}
        for chan, r in m.get("rapthor", {}).items():
            if r.get("final_image"):
                rsync(r["final_image"], d / "rapthor" / f"ch{chan}")
        print(f"pulled {o}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
