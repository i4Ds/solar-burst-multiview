#!/usr/bin/env python3
"""Joint observations for the bursts list (31 Dec 2026).

    python scripts/bursts_joint.py            # writes configs/active/active_joint.json

For every observation in configs/active/active_days.csv:

  mwa     archive metadata from the MWA TAP (start, end, duration, native time and
          frequency resolution, channels, array configuration, project, tiles)
  goes    GOES X-ray flares (NOAA SWPC list, through HEK) that overlap the observation,
          or end or start within 1 h of it
  stix    STIX flares during the observation (STIX-MWA stix_flares_with_mwa.csv)
  ecal    e-Callisto bursts during the observation, with the stations that saw them
          (STIX-MWA burst_mwa_pairs.csv)
  radio   Learmonth and ASSA burst counts in the scan (quiet-Sun radio check; noon days only)

GOES months are cached in configs/active/goes_flares/<YYYY-MM>.csv, so a rerun only asks
HEK for new months.
"""
from __future__ import annotations

import csv
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIST = ROOT / "configs" / "active" / "active_days.csv"
OUT = ROOT / "configs" / "active" / "active_joint.json"
GOES_DIR = ROOT / "configs" / "active" / "goes_flares"
RADIO = ROOT / "configs" / "quiet" / "quiet_noon_radio.csv"
SM = Path(os.environ.get("STIX_MWA", Path.home() / "Projects" / "STIX-MWA")) / "_results"
TAP = "https://vo.mwatelescope.org/mwa_asvo/tap"
COLS = ("obs_id, starttime_utc, stoptime_utc, duration, int_time, freq_res, channel_center_frequencies_mhz_csv, "
        "channel_count, mwa_array_configuration, projectid, obsname, good_tiles, total_tiles, dataqualityname, "
        "sun_elevation, mode")


def utc(s: str) -> datetime:
    s = s.strip().replace("Z", "").replace("T", " ")
    return datetime.fromisoformat(s[:19]).replace(tzinfo=timezone.utc)


def tap_meta(ids: list[str]) -> dict[str, dict]:
    import pyvo
    s = pyvo.dal.TAPService(TAP)
    out = {}
    for i in range(0, len(ids), 150):
        q = f"SELECT {COLS} FROM mwa.observation WHERE obs_id IN ({','.join(ids[i:i + 150])})"
        t = s.search(q, maxrec=1000).to_table()
        for r in t:
            d = {}
            for k in t.colnames:
                v = r[k]
                v = v.item() if hasattr(v, "item") else v
                d[k] = v.decode() if isinstance(v, bytes) else v
            out[str(d["obs_id"])] = d
    return out


def goes_month(ym: str) -> list[dict]:
    f = GOES_DIR / f"{ym}.csv"
    if f.exists():
        return list(csv.DictReader(open(f)))
    from sunpy.net import attrs as a, hek
    y, m = map(int, ym.split("-"))
    t0 = datetime(y, m, 1)
    t1 = datetime(y + (m == 12), m % 12 + 1, 1)
    r = hek.HEKClient().search(a.Time(t0, t1), a.hek.EventType("FL"), a.hek.FRM.Name == "SWPC")
    rows = [{"start": str(x["event_starttime"])[:19], "peak": str(x["event_peaktime"])[:19],
             "end": str(x["event_endtime"])[:19], "class": str(x["fl_goescls"] or ""),
             "ar": str(x["ar_noaanum"] or "")} for x in r]
    rows = list({(x["start"], x["peak"], x["class"]): x for x in rows}.values())
    rows.sort(key=lambda x: x["peak"])
    GOES_DIR.mkdir(parents=True, exist_ok=True)
    with open(f, "w", newline="") as fh:
        w = csv.DictWriter(fh, ["start", "peak", "end", "class", "ar"])
        w.writeheader()
        w.writerows(rows)
    print("GOES", ym, len(rows), flush=True)
    return rows


def main() -> None:
    days = list(csv.DictReader(open(LIST)))
    ids = [d["obs_id"] for d in days]
    old = json.load(open(OUT)) if OUT.exists() else {}
    have = {o: v["mwa"] for o, v in old.items() if v.get("mwa")}
    need = [o for o in ids if o not in have]
    if need:
        have.update(tap_meta(need))
    print("MWA metadata", len(have), "of", len(ids), flush=True)

    stix: dict[str, list] = {}
    for r in csv.DictReader(open(SM / "mwa_stix_overlap" / "stix_flares_with_mwa.csv")):
        for o in (r["mwa_obs_ids"] or "").split():
            stix.setdefault(o, []).append({
                "flare_id": r["flare_id"], "start": r["start_earth"][:19], "peak": r["peak_earth"][:19],
                "end": r["end_earth"][:19], "est_class": r["goes_est_class"], "goes_class": r["goes_class_at_flare"],
                "visible_from_earth": r["visible_from_earth"], "att_in": r["att_in"],
                "hpc_x": r["hpc_x_earth"], "hpc_y": r["hpc_y_earth"], "cts_25_50keV": r["cts_25_50keV"]})
    ecal: dict[str, list] = {}
    for r in csv.DictReader(open(SM / "ecallisto_mwa_bursts" / "burst_mwa_pairs.csv")):
        ecal.setdefault(r["mwa_obs_id"], []).append({
            "type": r["type"], "start": r["start"][:19], "end": r["end"][:19], "n_stations": r["n_stations"],
            "stations": r["stations"], "overlap_s": r["overlap_s"]})
    radio = {r["obs_id"]: r for r in csv.DictReader(open(RADIO))}

    out = {}
    for d in days:
        o = d["obs_id"]
        m = have.get(o) or {}
        t0 = utc(m.get("starttime_utc") or d["starttime_utc"])
        t1 = utc(m["stoptime_utc"]) if m.get("stoptime_utc") else t0 + timedelta(seconds=float(d["duration"] or 0))
        goes = []
        for ym in sorted({(t0 - timedelta(hours=1)).strftime("%Y-%m"), (t1 + timedelta(hours=1)).strftime("%Y-%m")}):
            for g in goes_month(ym):
                gs, ge = utc(g["start"]), utc(g["end"] or g["peak"])
                if ge >= t0 - timedelta(hours=1) and gs <= t1 + timedelta(hours=1):
                    g = dict(g, during=bool(ge >= t0 and gs <= t1))
                    goes.append(g)
        rr = radio.get(o)
        out[o] = {"mwa": m, "goes": goes, "stix": stix.get(o, []), "ecal": ecal.get(o, []),
                  "radio": ({k: rr[k] for k in ("lm_have", "lm_bursts_scan", "assa_have", "assa_bursts_scan")}
                            if rr else None)}
    OUT.write_text(json.dumps(out, indent=1, default=str))
    print("wrote", OUT, len(out))


if __name__ == "__main__":
    main()
