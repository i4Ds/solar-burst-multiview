#!/usr/bin/env python3
"""Build the active-Sun list, configs/active/active_days.csv (29 Dec 2026).

    python scripts/active_list.py [--qs-data ../../data/qs] [--handoff configs/active/quiet_handoff.csv]

One row per Sun observation that the active-Sun pipeline should image. Same first
columns as the quiet-Sun catalogue (obs_id ... cal_dt_h), so the controller's
load_catalogue reads it unchanged, then:

  group      why the day is on the list (order = priority):
             storm_imaged    imaged by the quiet pipeline, scan-mean peak above 10 MK
                             in at least 5 channels (a noise storm; André, 29 Dec 2026)
             storm_partial   imaged, above 10 MK in 1-4 channels
             frames_bright   imaged, single 10 s frames far brighter than the scan mean
                             (17 Sep 2014: solar or interference, not confirmed)
             radio_burst     Phase III, GOES-quiet, Learmonth/ASSA burst in the scan
             burst_event     burst candidates of docs/burst-imaging-plan.md (October 2026,
                             Perth); "October product" names the board products made then
             ecallisto_burst e-Callisto bursts (ASSA 56/57) during an archived MWA Sun
                             observation (STIX-MWA ecallisto_mwa_bursts, 4 Oct 2026), by strength
             stix_flare      STIX flares of estimated class M/X seen from Earth during an
                             archived MWA observation (STIX-MWA mwa_stix_overlap, 2 Oct 2026);
                             G0060 snapshots (IPS, 8-16 s, near the Sun) left out
             quiet_handoff   handed over by the quiet pipeline's activity step and not
                             in a group above (noise storm or bursts in its 10 s maps)
             goes_active     Phase III, flare of class C1 or above within 1 h
  evidence   the measured numbers that put the day there
  quiet_handoff  the quiet pipeline's reasons, for every day in its hand-off list
             (copy of /scratch/andre_csillaghy/qs/active_handoff.csv, 29 Dec 2026)
  data       where the visibilities are: qs (tar the quiet run used), nas (tar listed
             in configs/calculon_obs.csv or asvo_jobs.csv), embargoed, or asvo (none
             here: needs an ASVO request, only on André's go)

The storm_* and frames_bright groups are measured from the quiet pipeline's 10 s cubes
(<qs-data>/<obsid>/paircars/*_qs.npz, Stokes I, Rayleigh-Jeans with the cube beam).
"""
from __future__ import annotations

import argparse
import csv
import glob
import math
import os
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
Q = ROOT / "configs" / "quiet"
OUT = ROOT / "configs" / "active" / "active_days.csv"
BASE = ["obs_id", "starttime_utc", "duration", "obsname", "sun_alt", "ha_h", "channel_numbers_csv",
        "cal_obs_id", "cal_name", "cal_dt_h"]
EXTRA = ["group", "evidence", "data", "goes_max_class_1h", "quiet_handoff"]
ORDER = ["storm_imaged", "storm_partial", "frames_bright", "quiet_handoff", "radio_burst", "burst_event", "ecallisto_burst", "stix_flare",
         "goes_active"]
STIX = Path(os.environ.get("STIX_MWA", Path.home() / "Projects" / "STIX-MWA")) / "_results" / "mwa_stix_overlap" / "best_candidates_M_X_earth_archived.csv"
ECAL = STIX.parents[1] / "ecallisto_mwa_bursts" / "burst_ranking.csv"
BOARD = Path.home() / "mwa-board" / "board.json"


def oid(v) -> str:
    return str(int(float(v))) if v not in (None, "") else ""


def tb_mk(jy, mhz, bmaj, bmin):
    lam = 299792458.0 / (mhz * 1e6)
    om = math.pi * math.radians(bmaj / 3600) * math.radians(bmin / 3600) / (4 * math.log(2))
    return jy * 1e-26 * lam ** 2 / (2 * 1.380649e-23 * om) / 1e6


def cube_stats(d: Path) -> dict | None:
    """Per channel: brightest pixel of the scan mean and of any single frame (MK)."""
    rows = []
    for f in sorted(glob.glob(str(d / "paircars" / "*_qs.npz"))):
        z = np.load(f)
        for j, fm in enumerate(z["freqs"]):
            fm = float(fm)
            fm = fm / 1e6 if fm > 1e5 else fm
            b = z["beams"][j]
            c = z["data"][:, j]
            rows.append((fm, tb_mk(np.nanmax(np.nanmean(c, 0)), fm, b[0], b[1]),
                         tb_mk(np.nanmax(c), fm, b[0], b[1])))
    if not rows:
        return None
    a = np.array(rows)
    return {"n": len(a), "n10": int((a[:, 1] > 10).sum()), "max_mean": float(a[:, 1].max()),
            "med_mean": float(np.median(a[:, 1])), "max_ratio": float(np.nanmax(a[:, 2] / a[:, 1]))}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--qs-data", default=str(ROOT / "data" / "qs"),
                    help="pulled quiet-Sun products (data/qs in the main checkout)")
    ap.add_argument("--handoff", default=str(ROOT / "configs" / "active" / "quiet_handoff.csv"),
                    help="copy of the quiet pipeline's active_handoff.csv")
    a = ap.parse_args()
    qs = Path(a.qs_data)

    rows: dict[str, dict] = {}
    for p in (Q / "quiet_noon_2013_2015.csv", Q / "reference_days.csv", Q / "quiet_noon_phase3_2024_2026.csv"):
        for r in csv.DictReader(open(p)):
            r["obs_id"] = oid(r["obs_id"])
            r["cal_obs_id"] = oid(r.get("cal_obs_id"))
            rows.setdefault(r["obs_id"], r)
    goes = {oid(r["obs_id"]): r for r in csv.DictReader(open(Q / "quiet_noon_2013_2015_goes.csv"))}
    radio = {oid(r["obs_id"]): r for r in csv.DictReader(open(Q / "quiet_noon_radio.csv"))}
    on_nas = {oid(r["obsid"]) for r in csv.DictReader(open(ROOT / "configs" / "calculon_obs.csv"))}
    jobs: dict[str, str] = {}
    for r in csv.DictReader(open(ROOT / "configs" / "asvo_jobs.csv")):
        if r["role"] == "target" and r["obsid"]:
            s = r["state"]
            jobs[oid(r["obsid"])] = "nas" if s == "downloaded" else ("embargoed" if s == "embargoed" else jobs.get(oid(r["obsid"]), s))

    out: dict[str, dict] = {}

    def add(o: str, group: str, ev: str, base: dict | None = None):
        if o in out:
            return
        r = dict(base or rows.get(o) or {"obs_id": o})
        g = goes.get(o) or {}
        r["goes_max_class_1h"] = r.get("goes_max_class_1h") or g.get("goes_max_class_1h", "")
        r["group"], r["evidence"] = group, ev
        r["data"] = ("qs" if (qs / o / "derive.json").exists() else jobs.get(o) or ("nas" if o in on_nas else "asvo"))
        out[o] = r

    # 1. days the quiet pipeline imaged
    for d in sorted(qs.iterdir()) if qs.exists() else []:
        s = cube_stats(d) if d.is_dir() else None
        if not s:
            continue
        ev = (f"scan-mean peak {s['max_mean']:.0f} MK (median {s['med_mean']:.1f} MK over {s['n']} ch), "
              f"{s['n10']} ch above 10 MK; single frame up to {s['max_ratio']:.1f}x the scan mean")
        if s["n10"] >= 5:
            add(d.name, "storm_imaged", ev)
        elif s["n10"] >= 1:
            add(d.name, "storm_partial", ev)
        elif s["max_ratio"] >= 5:
            add(d.name, "frames_bright", ev + "; frequency drift, solar or interference not confirmed")

    # 1b. days the quiet pipeline handed over (only those it has finished)
    hand = {}
    if Path(a.handoff).exists():
        hand = {oid(r["obsid"]): r for r in csv.DictReader(open(a.handoff)) if r["cleanup_ok"] == "true"}
    for o, h in hand.items():
        add(o, "quiet_handoff", f"quiet activity step: {h['reasons']}")
        if out[o]["group"] == "quiet_handoff":
            out[o]["data"] = "qs"      # the quiet run had its visibilities
    for o, h in hand.items():
        out[o]["quiet_handoff"] = f"{h['reasons']} ({h['made']})"

    # 2. Phase III radio bursts on GOES-quiet days, then 3. burst candidates, then 4. GOES-active days
    p3 = [r for r in csv.DictReader(open(Q / "quiet_noon_phase3_2024_2026.csv"))]
    for r in p3:
        o = oid(r["obs_id"])
        rr = radio.get(o) or {}
        if r.get("goes_quiet") == "True" and rr.get("radio_quiet_scan_final") == "False":
            add(o, "radio_burst", f"Learmonth bursts in scan {rr.get('lm_bursts_scan') or '-'}, "
                                  f"ASSA {rr.get('assa_bursts_scan') or '-'}")
    import json
    made: dict[str, list[str]] = {}
    if BOARD.exists():
        for pr in json.load(open(BOARD))["products"]:
            pid = pr.get("id") or pr.get("product") or ""
            if pr.get("state") == "done":
                made.setdefault(pid.split("_")[0], []).append(pid)
    for r in csv.DictReader(open(ROOT / "configs" / "asvo" / "wanted-2026-10.csv")):
        if r["role"] != "target":
            continue
        o = oid(r["obsid"])
        base = rows.get(o) or {"obs_id": o, "starttime_utc": r["event_utc"]}
        add(o, "burst_event", f"e-Callisto/STIX-MWA candidate tier {r['tier']}, phase {r['phase']}, "
                              f"burst {r['event_utc']} UT, batch {r['batch']}"
                              + (f"; October product {' '.join(made[o])}" if o in made else ""), base)
        if o in made:
            out[o]["data"] = "nas"     # imaged in October, so its data were downloaded
    if ECAL.exists():
        for r in sorted(csv.DictReader(open(ECAL)), key=lambda r: -float(r["strength"] or 0)):
            o = oid(r["mwa_obs_at_peak"])
            if not o:
                continue
            add(o, "ecallisto_burst", f"e-Callisto type {r['type']} at {r['t_peak'][:19]} UT, ASSA strength "
                                      f"{float(r['strength']):.1f}, {r['n_stations']} stations, MWA {r['mwa_proj']} "
                                      f"{r['mwa_dur_s']} s", {"obs_id": o, "starttime_utc": r["t_peak"][:19]})
    if STIX.exists():
        for r in csv.DictReader(open(STIX)):
            if set(r["mwa_projects"].split()) <= {"G0060"} or r.get("visible_from_earth") != "True":
                continue
            o = oid(r["mwa_obs_ids"].replace(";", " ").split()[0])
            add(o, "stix_flare", f"STIX flare {r['flare_id']} est. {r['goes_est_class']}, peak {r['peak_earth'][:19]} UT "
                                 f"(Earth time) at ({float(r['hpc_x_earth']):.0f}\", {float(r['hpc_y_earth']):.0f}\"), "
                                 f"MWA {r['mwa_projects']} overlap {float(r['mwa_overlap_s']):.0f} s",
                {"obs_id": o, "starttime_utc": r["start_earth"][:19]})
    for r in p3:
        o = oid(r["obs_id"])
        if r.get("goes_quiet") != "True":
            rr = radio.get(o) or {}
            add(o, "goes_active", f"GOES {r.get('goes_n_flares_1h')} flare(s) within 1 h, max {r.get('goes_max_class_1h')}"
                                  + (f"; radio quiet in scan: {rr['radio_quiet_scan_final']}" if rr.get("radio_quiet_scan_final") else ""))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    rs = sorted(out.values(), key=lambda r: (ORDER.index(r["group"]), r.get("starttime_utc") or ""))
    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, BASE + EXTRA, extrasaction="ignore")
        w.writeheader()
        w.writerows(rs)
    from collections import Counter
    print(OUT, len(rs), dict(Counter(r["group"] for r in rs)), dict(Counter(r["data"] for r in rs)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
