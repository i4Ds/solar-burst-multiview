#!/usr/bin/env python3
"""Fetch AIA 193 Å for every quiet-Sun catalogue day and copy it to the pipeline's cache on calculon.

Not needed in normal use: the pipeline's figure stage fetches the JSOC synoptic 193 Å image
itself (quiet_paircars_aia.ensure_aia193, https, works from calculon's compute nodes). Kept to
fill /scratch/<user>/qs/aia/ ahead of time, for example with full-resolution images:

    python scripts/quiet_aia_prefetch.py [--first OBSID ...] [--no-sync]

One image per day, the one nearest the middle of the scan, named aia193_<YYYYmmddTHHMMSS>.fits
after that time (quiet_paircars_aia.ensure_aia193). Days already fetched are skipped; the cache
is synced every 10 days and at the end.
"""
from __future__ import annotations

import argparse
import csv
import subprocess
import sys
from pathlib import Path

from astropy.time import Time, TimeDelta

sys.path.insert(0, str(Path(__file__).resolve().parent))
from quiet_paircars_aia import AIA_DIR, ensure_aia193  # noqa: E402

from solarburst.config import REPO_ROOT  # noqa: E402

CAT = REPO_ROOT / "configs" / "quiet" / "quiet_noon_2013_2015.csv"
REMOTE = "calculon:/scratch/andre_csillaghy/qs/aia/"


def sync() -> None:
    subprocess.run(["rsync", "-a", "--include", "aia193_*.fits", "--exclude", "*", f"{AIA_DIR}/", REMOTE], check=False)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--first", nargs="*", default=[], help="obsids to fetch first")
    p.add_argument("--no-sync", action="store_true")
    a = p.parse_args(argv)
    rows = [r for r in csv.DictReader(open(CAT)) if r["obs_id"]]
    rows.sort(key=lambda r: (r["obs_id"] not in a.first, r["starttime_utc"]))
    ok = bad = 0
    for i, r in enumerate(rows, 1):
        mid = Time(r["starttime_utc"].rstrip("Z")) + TimeDelta(float(r["duration"]) / 2, format="sec")
        try:
            f = ensure_aia193(mid.isot[:19])
            ok += 1
            print(f"{i}/{len(rows)} {r['obs_id']} {f.name}", flush=True)
        except Exception as e:  # noqa: BLE001
            bad += 1
            print(f"{i}/{len(rows)} {r['obs_id']} FAILED {e}", flush=True)
        if not a.no_sync and i % 10 == 0:
            sync()
    if not a.no_sync:
        sync()
    print(f"done: {ok} fetched or present, {bad} failed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
