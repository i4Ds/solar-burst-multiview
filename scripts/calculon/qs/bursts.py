"""Bursts of one day at the native time step, with IDs, and the burst catalogue (30 Dec 2026).

    python -m qs.bursts <root> <obsid>          one day, then the catalogue
    python -m qs.bursts <root> --catalogue      only rebuild <root>/bursts.csv

Input: the helioprojective full-Stokes maps of each pair's final P-AIRCARS run
(steps._hpc_maps), one map per native time step (bursts recipe image_timeres).

Per channel (frequency as written in the map's file name, from P-AIRCARS):
  light curve   brightest point on the Sun (within flux_radius_rsun), Stokes I as T_B
                (Rayleigh-Jeans with the map's beam), V/I Q/I U/I there, its position,
                and the off-Sun noise (rms beyond off_sun_rsun) as T_B.
  background    running median over background_s.
  burst         consecutive frames, in the brightest point or in the source's total flux
                (region >= 50 % of the peak), above the background by more than sigma x the
                larger of the median off-Sun noise and the channel's scatter about the
                background (1.4826 x MAD), and by more than min_rise x the background (gaps of up to gap_frames frames closed), at
                least min_frames frames.

ID (docs/active-sun-pipeline.md "Burst IDs"): <obsid>_<YYYYMMDDThhmmss.s>_<MHz>,
UTC of the peak frame to 0.1 s, MHz to 2 decimals. Bursts of different channels
that overlap in time share event_id <obsid>_<YYYYMMDDThhmmss.s> (earliest start).
An ID never changes: on a rerun a burst whose start-end interval overlaps an old
one in the same channel keeps the old ID; several new bursts inside one old one
each get an ID with split_from = the old ID; old bursts not found again stay,
status gone.

First-frame test (stands in for the frame test K7 of fix F12, not written yet; 26 Nov
2024 deep dive, 30 Dec 2026). Each frame within first_frame_s of the scan start is
measured. It fails when (a) the median over all channels of its T_B / the median T_B
of the frames after the window is >= ff_jump (the channels jump together; on 26 Nov
2024 the median was 2.0, with 17 of 24 channels above 1.5),
and (b) in the burst's own channel either V/I collapses (|V/I| < ff_vi_drop x the
channel's median |V/I|, where that median is >= ff_vi_min) or the off-disk rms is
>= ff_rms x the channel's median. A burst whose peak frame fails gets origin
"instrumental", origin_test "first frame (F12)", and stays in the list. An early burst
whose frame passes keeps its origin, noted "scan start". Frames whose peak/off-disk rms is below
low_dr_frac x the channel's median are noted "low dynamic range" (origin unchanged).

origin: "solar" when the burst is seen within confirm_dt_s in a channel at least
confirm_df_mhz away (bursts are MHz wide); otherwise "unclassified". A single-frame
test never sets "instrumental"; the only instrumental case with evidence so far is
narrowband interference (< 0.2 MHz, one fine channel), which these 1.28 MHz maps
cannot see (it is flagged before P-AIRCARS, recipe paircars.rfi_flag).

Writes <root>/<obsid>/bursts/{bursts.csv,lightcurves.npz,bursts.json} and rebuilds
<root>/bursts.csv from every day's file.
"""
from __future__ import annotations

import csv
import datetime as dt
import math
import re
import sys
from pathlib import Path

import numpy as np

from qs.common import git_commit, read_json, recipe, write_json

DEFAULTS = {"flux_radius_rsun": 2.0, "off_sun_rsun": 2.5, "background_s": 15.0, "sigma": 5.0, "min_rise": 0.2,
            "first_frame_s": 12.0, "low_dr_frac": 0.2, "ff_jump": 1.5,
            "ff_vi_min": 0.3, "ff_vi_drop": 0.3, "ff_rms": 3.0,
            "pol_untrusted_from_year": 2024, "pol_untrusted_min_mhz": 180.0,
            "gap_frames": 1, "min_frames": 1, "confirm_df_mhz": 5.0, "confirm_dt_s": 1.0}
FIELDS = ["burst_id", "event_id", "obsid", "t_start", "t_peak", "t_end", "duration_s", "n_frames",
          "freq_mhz", "pair", "tb_peak_mk", "flux_sfu", "snr", "vi", "qi", "ui", "x_arcsec", "y_arcsec",
          "dt_s", "origin", "origin_test", "note", "stix_flare", "ecallisto", "goes_class",
          "split_from", "products", "run", "status"]


def cfg() -> dict:
    return {**DEFAULTS, **(recipe().get("bursts") or {})}


def parse_t(s: str) -> dt.datetime:
    """ISO time with any number of decimals (Python 3.10 on calculon reads only 0, 3 or 6)."""
    s = str(s).replace("Z", "").split("+")[0]
    base, _, frac = s.partition(".")
    return dt.datetime.strptime(base, "%Y-%m-%dT%H:%M:%S") + dt.timedelta(seconds=float("0." + (frac or "0")))


def _time(hd, name: str) -> dt.datetime:
    s = hd.get("DATE-OBS")
    if s:
        return parse_t(s)
    t = re.search(r"time_(\d{14}(?:\.\d+)?)", name).group(1)
    return dt.datetime.strptime(t[:14], "%Y%m%d%H%M%S") + dt.timedelta(seconds=float("0" + t[14:]))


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
    I = np.nan_to_num(d[0])
    on, off = r <= c["flux_radius_rsun"] * rsun, r >= c["off_sun_rsun"] * rsun
    Id = np.where(on, I, -np.inf)
    k = np.unravel_index(np.argmax(Id), I.shape)
    lam = 299792458.0 / (mhz * 1e6)
    om = math.pi * math.radians(hd["BMAJ"]) * math.radians(hd["BMIN"]) / (4 * math.log(2))
    to_mk = 1e-26 * lam ** 2 / (2 * 1.380649e-23 * om) / 1e6
    beam_pix = om / math.radians(abs(hd["CDELT1"]) / 3600) ** 2
    peak = float(I[k])
    region = on & (I >= 0.5 * peak) if peak > 0 else np.zeros_like(on)
    return {"t": _time(hd, path.name), "mhz": mhz, "tb_mk": peak * to_mk,
            "noise_mk": float(np.nanstd(I[off])) * to_mk if off.any() else np.nan,
            "dr": peak / float(np.nanstd(I[off])) if off.any() and np.nanstd(I[off]) > 0 else np.nan,
            "flux_sfu": float(I[region].sum() / beam_pix) / 1e4,
            "vi": float(d[3][k] / peak) if peak > 0 else np.nan,
            "qi": float(d[1][k] / peak) if peak > 0 else np.nan,
            "ui": float(d[2][k] / peak) if peak > 0 else np.nan,
            "x": float(x[k[1]]), "y": float(y[k[0]]), "file": str(path)}


def running_median(v: np.ndarray, n: int, mask: np.ndarray | None = None) -> np.ndarray:
    """Running median over n frames. At the ends the window keeps its length and moves
    inward (26 Nov 2024: a window cut at the last frame put the background halfway up a
    burst there). Frames in mask (burst frames) are left out of the median."""
    n = max(min(n, len(v)), 1)
    w = np.where(mask, np.nan, v) if mask is not None else v
    out = np.empty(len(v))
    for i in range(len(v)):
        a = min(max(0, i - n // 2), len(v) - n)
        seg = w[a:a + n]
        out[i] = np.nanmedian(seg) if np.isfinite(seg).any() else np.nanmedian(v[a:a + n])
    return out


def _above(v: np.ndarray, n: int, c: dict, noise: float = 0.0) -> tuple[np.ndarray, np.ndarray, float]:
    """Frames of light curve v above its background: background and scatter are measured
    without the burst frames themselves (two passes), so a burst cannot raise its own
    threshold (26 Nov 2024 deep dive, 30 Dec 2026)."""
    mask = np.zeros(len(v), bool)
    for _ in range(3):
        bg = running_median(v, n, mask)
        res = v - bg
        r = res[~mask] if (~mask).sum() >= 3 else res
        scale = max(noise, 1.4826 * float(np.nanmedian(np.abs(r - np.nanmedian(r)))))
        above = (res > c["sigma"] * scale) & (res > c["min_rise"] * bg)
        if (above == mask).all():
            break
        mask = above
    return above, bg, scale


def detect(fr: list[dict], c: dict) -> tuple[list[dict], dict]:
    """Bursts of one channel from its frames (sorted by time): frames above the background
    in the brightest point (T_B) or in the source's total flux (region >= 50 % of the peak;
    26 Nov 2024 04:02:33: the flux doubled while the brightest point rose 20 %)."""
    t = np.array([(f["t"] - fr[0]["t"]).total_seconds() for f in fr])
    tb = np.array([f["tb_mk"] for f in fr])
    fx = np.array([f["flux_sfu"] for f in fr])
    step = float(np.median(np.diff(t))) if len(t) > 1 else 0.0
    # at least 5 frames: at 10 s a 15 s window held 2 frames, whose median is no background
    n = max(int(round(c["background_s"] / step)) + 1, 5) if step > 0 else 1
    noise = float(np.nanmedian([f["noise_mk"] for f in fr]))
    # A noise storm varies far more than the off-Sun noise (26 Nov 2024 test, 30 Dec 2026: with
    # the off-Sun noise alone nearly every rise was a burst). The scale is the larger of the
    # off-Sun noise and the channel's own scatter about the background (1.4826 x MAD, without
    # the burst frames), and a burst must also be min_rise above the background.
    a_tb, bg, scale = _above(tb, n, c, noise)
    a_fx, bgf, scalef = _above(fx, n, c)
    above = a_tb | a_fx
    trig = np.where(a_tb & a_fx, "both", np.where(a_tb, "peak", "flux"))
    # close gaps of up to gap_frames frames between frames above
    idx = np.flatnonzero(above)
    for p, q in zip(idx[:-1], idx[1:]):
        if 1 < q - p <= c["gap_frames"] + 1:
            above[p:q] = True
    runs, i = [], 0
    while i < len(above):
        if above[i]:
            j = i
            while j + 1 < len(above) and above[j + 1]:
                j += 1
            runs.append((i, j))
            i = j + 1
        else:
            i += 1
    # frame edges halfway between time stamps (the stamps are uneven: 11.9-14 s on 2024-2026
    # days, 10.0-10.1 s in 2015), so a duration does not assume one fixed step
    mid = (t[1:] + t[:-1]) / 2 if len(t) > 1 else np.array([])
    edges = np.concatenate([[t[0] - (mid[0] - t[0] if len(mid) else step / 2)], mid,
                            [t[-1] + (t[-1] - mid[-1] if len(mid) else step / 2)]])
    dr = np.array([f.get("dr", np.nan) for f in fr])
    low = dr < c["low_dr_frac"] * np.nanmedian(dr)
    out = []
    for a, b in runs:
        if b - a + 1 < c["min_frames"]:
            continue
        k = a + int(np.argmax(tb[a:b + 1]))
        f = fr[k]
        out.append({"i0": a, "i1": b, "ipk": k, "t_start": fr[a]["t"], "t_end": fr[b]["t"], "t_peak": f["t"],
                    "n_frames": b - a + 1, "duration_s": round(float(edges[b + 1] - edges[a]), 2),
                    "freq_mhz": f["mhz"], "tb_peak_mk": round(f["tb_mk"], 3), "flux_sfu": round(f["flux_sfu"], 2),
                    "snr": round(float((f["tb_mk"] - bg[k]) / scale), 1) if scale > 0 else None,
                    "vi": round(f["vi"], 3), "qi": round(f["qi"], 3), "ui": round(f["ui"], 3),
                    "x_arcsec": round(f["x"]), "y_arcsec": round(f["y"]),
                    "dt_s": round(float(edges[k + 1] - edges[k]), 2),     # the peak frame's own length
                    "products": f["file"], "_early": bool(t[k] < c["first_frame_s"]), "_low_dr": bool(low[k]),
                    "_tkey": round(t[k], 1), "_late": bool(t[k] > t[-1] - c["first_frame_s"]), "_trig": sorted({str(x) for x in trig[a:b + 1][above[a:b + 1]]})})
    return out, {"t": t, "tb": tb, "bg": bg, "fx": fx, "bgf": bgf, "noise_mk": noise, "scale_mk": scale,
                 "scalef": scalef, "step": step, "t0": fr[0]["t"].isoformat()}


def _ts(t: dt.datetime) -> str:
    return t.strftime("%Y%m%dT%H%M%S") + f".{int(t.microsecond / 1e5)}"


def _iso(t: dt.datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-4]


def assign_ids(obsid: str, new: list[dict], old: list[dict], run: str) -> list[dict]:
    """IDs that never change (rerun matching by interval overlap in the same channel)."""
    def ov(a, b):
        return a["t_start"] <= b["t_end"] and b["t_start"] <= a["t_end"]
    oldp = [dict(o, t_start=parse_t(o["t_start"]), t_end=parse_t(o["t_end"]))
            for o in old if not o.get("split_from")]
    used: dict[str, list[dict]] = {}
    for b in new:
        m = [o for o in oldp if abs(float(o["freq_mhz"]) - b["freq_mhz"]) < 0.005 and ov(o, b)]
        b["burst_id"] = f"{obsid}_{_ts(b['t_peak'])}_{b['freq_mhz']:.2f}"
        b["split_from"] = ""
        if m:
            used.setdefault(m[0]["burst_id"], []).append(b)
    for oid, bs in used.items():
        if len(bs) == 1:
            bs[0]["burst_id"] = oid
        else:
            for b in bs:
                b["split_from"] = oid
                b["event_override"] = oid      # the old ID becomes the pieces' event
    found = {b["burst_id"] for b in new} | {b["split_from"] for b in new if b["split_from"]}
    gone = [dict(o, status="gone", note=(o.get("note") or "") + f" not found by run {run}")
            for o in old if o["burst_id"] not in found and o.get("status") != "gone"]
    gone += [o for o in old if o.get("status") == "gone" and o["burst_id"] not in found]
    # an old burst found again in pieces keeps its row, status split
    gone += [dict(o, status="split", note=(o.get("note") or "") + f" split by run {run}")
             for o in old if o["burst_id"] in used and len(used[o["burst_id"]]) > 1]
    return gone


def pol_trusted(m: str, fr: list[dict], c: dict) -> tuple[bool, str]:
    """Whether V/I of a channel may be used, and why not. Not on days from
    pol_untrusted_from_year at pol_untrusted_min_mhz and above: median |V/I| > 1 at the
    brightest point on 10 of 11 storm days from 2024-2026 above 180 MHz, none from
    2014-2015 (docs/deepdive-storm-days.md part 1; instrumental, cause not confirmed;
    Quiet-Sun session, 30 Dec 2026). Nor on any channel whose median |V/I| is above 1."""
    if fr[0]["t"].year >= c["pol_untrusted_from_year"] and float(m) >= c["pol_untrusted_min_mhz"]:
        return False, f"polarisation not trusted (>= {c['pol_untrusted_min_mhz']:.0f} MHz, {c['pol_untrusted_from_year']} or later)"
    if np.nanmedian([abs(f["vi"]) for f in fr]) > 1.05:
        return False, "polarisation not trusted (channel median |V/I| > 1)"
    return True, ""


def first_frame_test(chans: dict[str, list[dict]], c: dict) -> dict:
    """{mhz: {t_rel (0.1 s): {"jump", "vi_drop", "rms_high", "fail"}}} for the frames within
    first_frame_s of each channel's first frame (see module doc)."""
    per, jumps = {}, {}
    for m, fr in chans.items():
        t = np.array([(f["t"] - fr[0]["t"]).total_seconds() for f in fr])
        tb = np.array([f["tb_mk"] for f in fr])
        after = tb[(t >= c["first_frame_s"]) & (t < 3 * c["first_frame_s"])]
        ref = float(np.nanmedian(after)) if after.size else np.nan
        vi = np.array([abs(f["vi"]) for f in fr])
        rms = np.array([f["noise_mk"] for f in fr])
        mvi, mrms = float(np.nanmedian(vi)), float(np.nanmedian(rms))
        ok = pol_trusted(m, fr, c)[0] and mvi >= c["ff_vi_min"]   # else T_B jump + rms only
        per[m] = {}
        for i in np.flatnonzero(t < c["first_frame_s"]):
            k = round(float(t[i]), 1)
            j = bool(ref > 0 and tb[i] >= c["ff_jump"] * ref)
            per[m][k] = {"jump": j, "ratio": round(float(tb[i] / ref), 2) if ref > 0 else None,
                         # V/I only where the channel's polarisation can be trusted (pol_trusted)
                         "vi_usable": bool(ok),
                         "vi_drop": bool(ok and vi[i] < c["ff_vi_drop"] * mvi),
                         "rms_high": bool(mrms > 0 and rms[i] >= c["ff_rms"] * mrms),
                         "vi": round(float(vi[i]), 3), "vi_median": round(mvi, 3),
                         "rms_over_median": round(float(rms[i] / mrms), 2) if mrms > 0 else None}
            if ref > 0:
                jumps.setdefault(k, []).append(float(tb[i] / ref))
    together = {k: bool(np.median(v) >= c["ff_jump"]) for k, v in jumps.items()}
    for m in per:
        for k, x in per[m].items():
            x["all_jump"] = together.get(k, False)
            x["median_ratio"] = round(float(np.median(jumps[k])), 2) if k in jumps else None
            x["fail"] = bool(x["all_jump"] and (x["vi_drop"] or x["rms_high"]))
    return per


def classify(bursts: list[dict], c: dict) -> None:
    """origin and event_id across channels."""
    for b in bursts:
        if b.get("_first"):     # the first-frame test failed (first_frame_test)
            b["origin"], b["origin_test"] = "instrumental", "first frame (F12)"
            b["note"] = "peak in the first frame of the scan"
            continue
        if b.get("_jump_only"):
            b["origin"], b["origin_test"] = "unclassified", "first frame (F12) not decidable"
            b["note"] = "all channels jump in this frame; V/I not usable and noise normal in this channel"
            continue
        others = sorted({o["freq_mhz"] for o in bursts if not o.get("_first") and not o.get("_jump_only") and abs(o["freq_mhz"] - b["freq_mhz"]) >= c["confirm_df_mhz"]
                         and o["t_start"] - dt.timedelta(seconds=c["confirm_dt_s"]) <= b["t_end"]
                         and b["t_start"] - dt.timedelta(seconds=c["confirm_dt_s"]) <= o["t_end"]})
        if others:
            b["origin"], b["origin_test"] = "solar", "multi-channel"
            b["note"] = f"also at {', '.join(f'{m:.2f}' for m in others[:6])}{' ...' if len(others) > 6 else ''} MHz"
        else:
            b["origin"], b["origin_test"], b["note"] = "unclassified", "multi-channel", "one channel only"
    for b in bursts:
        if b.get("_trig") == ["flux"]:
            b["note"] = (b["note"] + "; " if b.get("note") else "") + "found in the source flux only"
        if abs(b.get("vi") or 0) > 1.05 and not b.get("_bad_pol"):   # |V| > I cannot be
            b["note"] = (b["note"] + "; " if b.get("note") else "") + "|V/I| > 1, polarisation not trusted"
        if b.get("_late"):
            b["note"] = (b["note"] + "; " if b.get("note") else "") + "scan end"
        if b.get("_low_dr"):
            b["note"] = (b["note"] + "; " if b.get("note") else "") + "low dynamic range frame"
    # events: bursts linked by time overlap, any channel
    bs = sorted(bursts, key=lambda b: b["t_start"])
    end, ev = None, None
    for b in bs:
        if end is None or b["t_start"] > end:
            ev, end = b["t_start"], b["t_end"]
        else:
            end = max(end, b["t_end"])
        b["_ev"] = ev


def day(root: Path, obsid: str) -> list[dict]:
    from qs.steps import _hpc_maps
    c = cfg()
    d = read_json(root / obsid / "derive.json")
    out = root / obsid / "bursts"
    out.mkdir(parents=True, exist_ok=True)
    run = f"{recipe().get('tag_prefix', 'qs')}{recipe()['version']} {git_commit()}"
    new, curves, chans = [], {}, {}
    for pair in sorted(d.get("pairs") or {}, key=lambda s: int(s.split("-")[0])):
        per: dict[float, list] = {}
        for f in _hpc_maps(obsid, pair, d["datedir"]):
            r = frame(f, c)
            if r:
                per.setdefault(r["mhz"], []).append(r)
        for mhz, fr in per.items():
            fr.sort(key=lambda x: x["t"])
            chans[f"{mhz:.2f}"] = fr
            bs, lc = detect(fr, c)
            for b in bs:
                b["pair"] = pair
            new += bs
            curves[f"{mhz:.2f}"] = lc
    ff = first_frame_test(chans, c)
    bad_pol = {m: why for m, fr in chans.items() for ok, why in [pol_trusted(m, fr, c)] if not ok}
    for b in new:
        x = ff.get(f"{b['freq_mhz']:.2f}", {}).get(b["_tkey"], {}) if b.get("_early") else {}
        b["_first"] = bool(x.get("fail"))
        # the channels jumped together but this channel cannot tell (V/I not usable, noise normal)
        b["_jump_only"] = bool(x.get("all_jump") and not x.get("fail") and not x.get("vi_usable"))
    for b in new:
        b["_bad_pol"] = f"{b['freq_mhz']:.2f}" in bad_pol
    classify(new, c)
    for b in new:
        if b.get("_early") and not b["_first"]:
            b["note"] = (b["note"] + "; " if b.get("note") else "") + "scan start"
        if f"{b['freq_mhz']:.2f}" in bad_pol:
            b["note"] = (b["note"] + "; " if b.get("note") else "") + bad_pol[f"{b['freq_mhz']:.2f}"]
    old = list(csv.DictReader(open(out / "bursts.csv"))) if (out / "bursts.csv").exists() else []
    gone = assign_ids(obsid, new, old, run)
    rows = []
    for b in new:
        rows.append({**{k: b.get(k, "") for k in FIELDS}, "obsid": obsid,
                     "event_id": b.get("event_override") or f"{obsid}_{_ts(b['_ev'])}", "t_start": _iso(b["t_start"]),
                     "t_peak": _iso(b["t_peak"]), "t_end": _iso(b["t_end"]), "freq_mhz": f"{b['freq_mhz']:.2f}",
                     "run": run, "status": "ok"})
    rows += [{k: g.get(k, "") for k in FIELDS} for g in gone]
    rows.sort(key=lambda r: (r["t_peak"], float(r["freq_mhz"])))
    with open(out / "bursts.csv.tmp", "w", newline="") as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        w.writerows(rows)
    (out / "bursts.csv.tmp").rename(out / "bursts.csv")
    np.savez_compressed(out / "lightcurves.npz", **{f"{k}_{n}": np.asarray(v[n]) for k, v in curves.items()
                                                    for n in ("t", "tb", "bg", "fx", "bgf")},
                        meta=np.array([str({k: {"noise_mk": v["noise_mk"], "scale_mk": v["scale_mk"], "scalef": v["scalef"], "step": v["step"],
                                                "t0": v["t0"]}
                                            for k, v in curves.items()})]))
    ok = [r for r in rows if r["status"] == "ok"]
    write_json(out / "bursts.json", {"obsid": obsid, "made": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
                                     "code_commit": git_commit(), "settings": c, "channels": len(curves),
                                     "bursts": len(ok), "solar": sum(r["origin"] == "solar" for r in ok),
                                     "events": len({r["event_id"] for r in ok}), "gone": len(rows) - len(ok),
                                     "first_frame_test": {m: {str(k): v for k, v in x.items()} for m, x in ff.items()}})
    print(f"BURSTS {obsid}: {len(ok)} bursts in {len(curves)} channels, "
          f"{sum(r['origin'] == 'solar' for r in ok)} solar, {len({r['event_id'] for r in ok})} events")
    catalogue(root)
    return rows


def catalogue(root: Path) -> Path:
    rows = []
    for p in sorted(root.glob("*/bursts/bursts.csv")):
        rows += list(csv.DictReader(open(p)))
    out = root / "bursts.csv"
    with open(out.with_suffix(".csv.tmp"), "w", newline="") as f:
        w = csv.DictWriter(f, FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    out.with_suffix(".csv.tmp").rename(out)
    print(f"CATALOGUE {out} {len(rows)} rows")
    return out


def main(argv: list[str] | None = None) -> int:
    a = argv or sys.argv[1:]
    root = Path(a[0])
    if a[1] == "--catalogue":
        catalogue(root)
        return 0
    rows = day(root, a[1])
    return 0 if rows is not None else 1


if __name__ == "__main__":
    raise SystemExit(main())
