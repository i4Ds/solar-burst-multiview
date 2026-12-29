"""Tests of qs/activity.py on synthetic helioprojective maps (laptop, no Slurm).

    cd scripts/calculon && python -m qs.test_activity

Days: a quiet disk (quiet); a compact, strongly circularly polarised source in every
channel (active, noise storm); a bright frame in one channel only, as narrowband
interference (quiet: not a burst); a bright frame in both channels of one pair only
(quiet: as TV/DAB at 178 MHz); a bright frame in two pairs at the same time (active, burst); no maps (unknown, not handed over). Then the hand-off list.
"""
from __future__ import annotations

import csv
import json
import tempfile
from pathlib import Path

import numpy as np

N, CDELT, RSUN = 120, 43.4, 950.0
MHZ = {"103-104": (131.84, 133.12), "113-114": (144.64, 145.92)}


def write_map(path: Path, mhz: float, src: float = 0.0, v: float = 0.0, srcpos=(-500.0, 200.0)) -> None:
    from astropy.io import fits
    x = (np.arange(N) + 1 - N / 2) * CDELT
    xx, yy = np.meshgrid(x, x)
    r = np.hypot(xx, yy)
    I = np.where(r <= 1.1 * RSUN, 1.0, 0.0) + 0.01 * np.random.default_rng(1).standard_normal((N, N))
    g = src * np.exp(-((xx - srcpos[0]) ** 2 + (yy - srcpos[1]) ** 2) / (2 * 150.0 ** 2))
    I = I + g
    V = v * g
    d = np.stack([I, np.zeros_like(I), np.zeros_like(I), V])[:, None].astype(np.float32)
    h = fits.Header()
    h.update(CTYPE1="HPLN-TAN", CTYPE2="HPLT-TAN", CDELT1=CDELT, CDELT2=CDELT, CRPIX1=N / 2, CRPIX2=N / 2,
             CRVAL1=0.0, CRVAL2=0.0, RSUN_OBS=RSUN, BMAJ=300 / 3600, BMIN=250 / 3600, BUNIT="JY/BEAM")
    fits.writeto(path, d, h, overwrite=True)


def make_day(root: Path, obsid: str, kind: str) -> None:
    (root / obsid).mkdir(parents=True)
    (root / obsid / "derive.json").write_text(json.dumps({"datedir": "20140712", "pairs": {p: {} for p in MHZ}}))
    if kind == "none":
        return
    for pair, mhzs in MHZ.items():
        d = root / "maps" / obsid / pair
        d.mkdir(parents=True)
        for k in range(10):
            t = f"20140712042{k:01d}00.0"
            for m in mhzs:
                src, v = 0.0, 0.0
                if kind == "storm":
                    src, v = 6.0, 0.9
                if kind == "rfi" and m == 131.84 and k == 5:
                    src = 4.0
                if kind == "burst" and k == 5:                      # both pairs, 13 MHz apart
                    src = 4.0
                if kind == "onepair" and pair == "103-104" and k == 5:   # TV/DAB-like: one pair only
                    src = 4.0
                write_map(d / f"time_{t}_freq_{m}_pol_IQUV_pbcor_HPC.fits", m, src, v)


def main() -> int:
    from qs import activity, steps
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        steps._hpc_maps = lambda obsid, pair, datedir: sorted((root / "maps" / obsid / pair).glob("*.fits"))
        activity.recipe = lambda: {"activity": {}}
        activity.git_commit = lambda: "test"
        want = {"1000000001": ("quiet", "quiet"), "1000000002": ("storm", "active"),
                "1000000003": ("rfi", "quiet"), "1000000004": ("burst", "active"), "1000000005": ("none", "unknown"),
                "1000000006": ("onepair", "quiet")}
        for ob, (kind, _) in want.items():
            make_day(root, ob, kind)
        # storm day: self-calibration failed on pair 113-114 (S01) -> those channels not judged
        q = root / "1000000002" / "qa" / "113-114"
        q.mkdir(parents=True)
        q.joinpath("qa.json").write_text(json.dumps({"results": [
            {"id": "S01", "status": "fail", "where": "ch 113", "message": "missing: intselfcal, polselfcal"},
            {"id": "S01", "status": "fail", "where": "ch 114", "message": "missing: intselfcal"}]}))
        q = root / "1000000002" / "qa" / "103-104"      # polarisation marker only: still judged
        q.mkdir(parents=True)
        q.joinpath("qa.json").write_text(json.dumps({"results": [
            {"id": "S01", "status": "fail", "where": "ch 103", "message": "missing: polselfcal"}]}))
        for ob, (kind, verdict) in want.items():
            res = activity.day(root, ob)
            assert res["verdict"] == verdict, (kind, res["verdict"], res["reasons"])
        st = json.loads((root / "1000000002" / "activity.json").read_text())
        assert sorted(n["mhz"] for n in st["not_judged"]) == [144.64, 145.92], st["not_judged"]
        assert all(c["pair"] == "103-104" for c in st["channels"]), st["channels"]
        rfi = json.loads((root / "1000000003" / "activity.json").read_text())
        ch = next(c for c in rfi["channels"] if c["mhz"] == 131.84)
        assert ch["burst_frames"] and not ch["bursts_confirmed"], ch
        b = json.loads((root / "1000000004" / "activity.json").read_text())
        assert all(c["bursts_confirmed"] for c in b["channels"])
        (root / "1000000002" / "state").mkdir()
        (root / "1000000002" / "state" / "cleanup.ok").write_text("")
        rows = list(csv.DictReader(activity.handoff(root).open()))
        assert [r["obsid"] for r in rows] == ["1000000002", "1000000004"], rows
        assert rows[0]["cleanup_ok"] == "true" and rows[1]["cleanup_ok"] == "false", rows
    print("ALL ACTIVITY TESTS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
