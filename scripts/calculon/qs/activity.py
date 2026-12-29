"""Solar activity in a quiet-Sun day, and the hand-off to the active-Sun pipeline.

André, 29 Dec 2026: "all solar activity should be kept. so if you find a noise storm,
this should be moved to the active sun pipeline." The quiet-Sun tests look for
instrumental effects only; this step looks at the Sun itself, on the final 10 s
helioprojective maps of every channel, and says whether the day is active.

Per channel and 10 s frame (within flux_radius_rsun of disk centre, Stokes I in MK):
  contrast     brightest point over the disk level (the disk_percentile percentile of
               the positive pixels, as the quiet-Sun tests' disk level)
  v_over_i     Stokes V / I at the brightest point
  beams        area above half the brightest point, in beams (a compact source is a few)
Per channel: medians over the frames, and burst frames: frames whose brightest point is
above burst_factor x the channel's median frame and whose brightest point is at least
burst_contrast x the disk level.

A channel is a noise storm when its median contrast >= storm_contrast and its median
|V/I| >= storm_v_over_i and it is compact (median beams <= compact_beams). A burst frame
counts only when a channel at least burst_df_mhz away (another pair) has a burst frame
within burst_dt_s: solar bursts are megahertz wide; narrowband interference sits in one
channel (12 Jul 2014, 131.84 MHz, interference at 132.015 MHz), and bright frames in both
channels of one pair at 178 MHz on 12 Jul 2014 and 1 Dec 2015 fall in the digital TV and
DAB band (174-230 MHz). 27 Aug 2014 04:19:55 (178-218 MHz, 25-37 x the disk) is a burst.
The median brightest point is reported too (bright_channels, >= bright_mk): a day can be
far above 1 MK because of its flux scale, so brightness alone does not hand it over.

Verdict: active when >= storm_min_channels channels are noise storms or at least one
burst is seen in two channels; quiet otherwise; unknown when there are no maps.
Thresholds: recipe activity: (configs/quiet/recipe.yaml).

Writes <root>/<obsid>/activity.json, and rewrites <root>/active_handoff.csv (all active
days; read only by the active-Sun pipeline, docs/active-sun-pipeline.md "Intake").

    python -m qs.activity <root> <obsid>        one day, then the hand-off list
    python -m qs.activity <root> --all          every day with an activity.json or final maps
    python -m qs.activity <root> --handoff      only rewrite the hand-off list
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import math
import os
import re
import sys
from pathlib import Path

import numpy as np

from qs.common import State, git_commit, read_json, recipe, rfi_summary, write_json

DEFAULTS = {"flux_radius_rsun": 2.0, "disk_percentile": 95, "storm_contrast": 3.0,
            "storm_v_over_i": 0.3, "compact_beams": 30, "storm_min_channels": 2, "bright_mk": 10.0,
            "burst_factor": 2.0, "burst_contrast": 3.0, "burst_df_mhz": 5.0, "burst_dt_s": 6.0}
FIELDS = ["obsid", "date", "made", "reasons", "active_channels", "quiet_root", "cleanup_ok"]


def cfg() -> dict:
    return {**DEFAULTS, **(recipe().get("activity") or {})}


def frame(path: Path, c: dict) -> dict | None:
    from astropy.io import fits
    with fits.open(path) as h:
        hd = h[0].header
        d = np.squeeze(np.asarray(h[0].data, dtype=float))
    if d.ndim != 3 or d.shape[0] != 4:
        return None
    mhz = float(re.search(r"_freq_([\d.]+)_", path.name).group(1))
    ny, nx = d.shape[1:]
    x = (np.arange(nx) + 1 - hd["CRPIX1"]) * hd["CDELT1"] + hd.get("CRVAL1", 0.0)
    y = (np.arange(ny) + 1 - hd["CRPIX2"]) * hd["CDELT2"] + hd.get("CRVAL2", 0.0)
    rsun = float(hd.get("RSUN_OBS") or 960.0)
    r = np.hypot(*np.meshgrid(x, y))
    disk = r <= c["flux_radius_rsun"] * rsun
    I, V = np.nan_to_num(d[0]), np.nan_to_num(d[3])
    pos = I[disk & (I > 0)]
    if not pos.size:
        return None
    level = float(np.percentile(pos, c["disk_percentile"]))
    Id = np.where(disk, I, -np.inf)
    k = np.unravel_index(np.argmax(Id), I.shape)
    peak = float(I[k])
    # brightness temperature (Rayleigh-Jeans) from the beam
    lam = 299792458.0 / (mhz * 1e6)
    om = math.pi * math.radians(hd["BMAJ"]) * math.radians(hd["BMIN"]) / (4 * math.log(2))
    mk = peak * 1e-26 * lam ** 2 / (2 * 1.380649e-23 * om) / 1e6
    beam_pix = om / math.radians(abs(hd["CDELT1"]) / 3600) ** 2
    t = re.search(r"time_(\d{14}(?:\.\d)?)", path.name).group(1)
    return {"time": t, "mhz": mhz, "peak_mk": round(mk, 4),
            "contrast": round(peak / level, 3) if level > 0 else None,
            "v_over_i": round(float(V[k] / peak), 4) if peak > 0 else None,
            "beams": round(float((Id >= 0.5 * peak).sum() / beam_pix), 1),
            "x_as": round(float(x[k[1]])), "y_as": round(float(y[k[0]]))}


def _sec(t: str) -> float:
    return dt.datetime.strptime(t[:14], "%Y%m%d%H%M%S").timestamp() + (float("0" + t[14:]) if len(t) > 14 else 0.0)


def channel(fr: list[dict], c: dict) -> dict:
    p = np.array([f["peak_mk"] for f in fr])
    med = float(np.median(p))
    con = np.array([f["contrast"] for f in fr if f["contrast"] is not None])
    vi = np.array([abs(f["v_over_i"]) for f in fr if f["v_over_i"] is not None])
    bm = np.array([f["beams"] for f in fr])
    out = {"frames": len(fr), "median_peak_mk": round(med, 3), "max_peak_mk": round(float(p.max()), 3),
           "contrast_median": round(float(np.median(con)), 2) if con.size else None,
           "v_over_i_median": round(float(np.median(vi)), 3) if vi.size else None,
           "beams_median": round(float(np.median(bm)), 1),
           "frame_max_over_median": round(float(p.max() / med), 2) if med > 0 else None,
           "burst_frames": [f["time"] for f in fr if med > 0 and f["peak_mk"] > c["burst_factor"] * med
                            and (f["contrast"] or 0) >= c["burst_contrast"]]}
    out["storm"] = bool(out["contrast_median"] is not None and out["contrast_median"] >= c["storm_contrast"]
                        and out["v_over_i_median"] is not None and out["v_over_i_median"] >= c["storm_v_over_i"]
                        and out["beams_median"] <= c["compact_beams"])
    return out


def no_selfcal(root: Path, obsid: str, pair: str) -> set[int]:
    """Coarse channels of a pair whose intensity self-calibration failed (test S01 fails with
    "intselfcal" missing; a missing polarisation marker alone is common and harmless here:
    12 Jul, 15 Oct 2014, 26 Nov 2024). P-AIRCARS
    then images with the calibrator solutions alone (7 Jan 2025: 5 MK, dynamic range 4), so
    such maps say nothing about the Sun. Other poor bands are judged: a failed quiet-Sun
    test can come from the Sun itself, and most noise-storm days have poor bands."""
    q = read_json(root / obsid / "qa" / pair / "qa.json") or {}
    return {int(m.group(1)) for r in q.get("results", [])
            if r.get("id") == "S01" and r.get("status") == "fail" and "intselfcal" in str(r.get("message"))
            and (m := re.search(r"ch (\d+)", str(r.get("where"))))}


def day(root: Path, obsid: str) -> dict:
    from qs.steps import _hpc_maps
    c = cfg()
    d = read_json(root / obsid / "derive.json")
    chans: dict[float, dict] = {}
    not_judged: list[dict] = []
    for pair in sorted(d.get("pairs") or {}, key=lambda s: int(s.split("-")[0])):
        skip = no_selfcal(root, obsid, pair)
        per: dict[float, list] = {}
        for f in _hpc_maps(obsid, pair, d["datedir"]):
            r = frame(f, c)
            if r:
                per.setdefault(r["mhz"], []).append(r)
        for mhz, fr in per.items():
            if round(mhz / 1.28) in skip:
                not_judged.append({"pair": pair, "mhz": mhz, "reason": "intensity self-calibration failed (S01)"})
                continue
            fr.sort(key=lambda x: x["time"])
            chans[mhz] = {"pair": pair, "mhz": mhz, **channel(fr, c), "frames_detail": fr}
    # a burst frame counts when another channel has one within burst_dt_s
    for mhz, ch in chans.items():
        conf = []
        for t in ch["burst_frames"]:
            s = _sec(t)
            others = [m for m, o in chans.items() if abs(m - mhz) >= c["burst_df_mhz"] and any(abs(_sec(u) - s) <= c["burst_dt_s"] for u in o["burst_frames"])]
            if others:
                conf.append({"time": t, "also_in_mhz": sorted(others)})
        ch["bursts_confirmed"] = conf
        ch["active"] = ch["storm"] or bool(conf)
    storms = [m for m, ch in chans.items() if ch["storm"]]
    bursts = [m for m, ch in chans.items() if ch["bursts_confirmed"]]
    bright = [m for m, ch in chans.items() if ch["median_peak_mk"] >= c["bright_mk"]]
    reasons = []
    if len(storms) >= c["storm_min_channels"]:
        reasons.append(f"noise storm in {len(storms)} channels")
    if bursts:
        reasons.append(f"bursts in {len(bursts)} channels")
    verdict = "unknown" if not chans else ("active" if reasons else "quiet")
    res = {"obsid": obsid, "date": d.get("datedir", ""), "made": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
           "code_commit": git_commit(), "verdict": verdict, "reasons": reasons,
           "bright_channels": sorted(bright), "not_judged": not_judged, "thresholds": c,
           # which pairs ran with interference flagging; "mixed" days were not made with one method
           "interference_flagging": rfi_summary(root, obsid),
           "channels": [{k: v for k, v in ch.items()} for _, ch in sorted(chans.items())]}
    write_json(root / obsid / "activity.json", res)
    print(f"ACTIVITY {obsid} {verdict} {'; '.join(reasons)}")
    return res


def handoff(root: Path) -> Path:
    rows = []
    for a in sorted(root.glob("*/activity.json")):
        j = read_json(a)
        if j.get("verdict") != "active":
            continue
        ob = j["obsid"]
        rows.append({"obsid": ob, "date": j.get("date", ""), "made": j.get("made", ""),
                     "reasons": ";".join(j.get("reasons", [])),
                     "active_channels": ";".join(f"{ch['mhz']:.2f}" for ch in j["channels"] if ch.get("active")),
                     "quiet_root": str(root / ob),
                     "cleanup_ok": str(State(root, ob).get("cleanup") == "ok").lower()})
    out = root / "active_handoff.csv"
    tmp = out.with_suffix(f".csv.tmp{os.getpid()}")
    with tmp.open("w", newline="") as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        w.writerows(rows)
    os.replace(tmp, out)
    print(f"HANDOFF {out} {len(rows)} active days")
    return out


def main(argv: list[str] | None = None) -> int:
    a = argv if argv is not None else sys.argv[1:]
    root = Path(a[0])
    if a[1] == "--all":
        for p in sorted(root.glob("*/derive.json")):
            from qs.steps import _hpc_maps
            d = read_json(p)
            if not any(_hpc_maps(p.parent.name, pr, d.get("datedir", "")) for pr in (d.get("pairs") or {})):
                continue        # calibrators and days without maps yet
            try:
                day(root, p.parent.name)
            except Exception as e:  # noqa: BLE001  one bad day must not stop the others
                print(f"ACTIVITY {p.parent.name} error {e!r}")
    elif a[1] != "--handoff":
        day(root, a[1])
    handoff(root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
