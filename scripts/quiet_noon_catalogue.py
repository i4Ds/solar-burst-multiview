#!/usr/bin/env python
"""Noon quiet-Sun catalogue from the MWA archive (G0002, Phase I 2013-2015 and Phase III 2024-2026).

One Sun observation per day, the one closest to local solar noon, with the nearest
archived same-channel calibrator and the GOES flare activity around it.

    python scripts/quiet_noon_catalogue.py fetch        # MWA TAP -> data/quiet/tap/*.parquet (cache)
    python scripts/quiet_noon_catalogue.py goes         # HEK GOES flare list -> data/quiet/goes_flares.parquet
    python scripts/quiet_noon_catalogue.py build        # -> configs/quiet/quiet_noon_<years>.csv
    python scripts/quiet_noon_catalogue.py check        # compare Phase I with quiet_noon_2013_2015.csv

Rules are in configs/quiet/README.md.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data/quiet/tap"
GOES_CACHE = ROOT / "data/quiet/goes_flares.parquet"
OLD_CSV = ROOT / "configs/quiet/quiet_noon_2013_2015.csv"
TAP_URL = "https://vo.mwatelescope.org/mwa_asvo/tap"

# The two parts of the catalogue. Phase II is left out on purpose.
PARTS = {
    "phase1": dict(years=range(2013, 2016), array="Phase I", mode="HW_LFILES"),
    "phase3": dict(years=range(2024, 2027), array="Phase III", mode="MWAX_CORRELATOR"),
}
COLS = ("obs_id, starttime_utc, duration, obsname, creator, projectid, mode, dataqualityname, "
        "deleted_flag, mwa_array_configuration, sun_pointing_distance, sun_elevation, "
        "azimuth_pointing, elevation_pointing, ra_pointing, dec_pointing, calibration, "
        "channel_numbers_csv, total_archived_data_bytes, int_time, freq_res")

# Calibrator names as used in recipe.yaml (obsname suffixes dropped).
CAL_NAMES = ["HydA", "CenA", "PicA", "HerA", "3C444", "PKS2356", "VirA", "3C392", "3C161",
             "3C123", "3C409", "3C353", "PKS0408", "ForA", "TauA", "CasA", "CygA", "3C286"]
EXCLUDED_CAL = {"3C392"}  # W44, extended (~30'), see configs/quiet/README.md
MAX_DT_H = 24.0


def gps_month(year: int, month: int) -> int:
    from astropy.time import Time
    return int(Time(f"{year}-{month:02d}-01T00:00:00", scale="utc").gps)


def tap_query(adql: str, timeout: float = 300, tries: int = 4) -> pd.DataFrame:
    """Synchronous TAP query with a timeout (pyvo's search can hang for good on this server)."""
    import io
    import time
    import requests
    from astropy.io.votable import parse_single_table
    for k in range(tries):
        try:
            r = requests.post(f"{TAP_URL}/sync", timeout=timeout,
                              data=dict(REQUEST="doQuery", LANG="ADQL", FORMAT="votable",
                                        MAXREC=200000, QUERY=adql))
            r.raise_for_status()
            return parse_single_table(io.BytesIO(r.content)).to_table().to_pandas()
        except (requests.RequestException, ValueError) as err:
            print(f"  TAP try {k + 1} failed: {err}")
            time.sleep(10)
    raise RuntimeError("TAP query failed")


def fetch(part: str, year: int, force: bool = False) -> pd.DataFrame:
    """All archived observations of one year in the part's array layout: G0002, plus any project's calibration scans."""
    out = CACHE / f"{part}_{year}.parquet"
    if out.exists() and not force:
        return pd.read_parquet(out)
    p = PARTS[part]
    parts = []
    for m in range(1, 13):  # month by month: whole-year queries hang
        g0 = gps_month(year, m)
        g1 = gps_month(year + (m == 12), m % 12 + 1)
        where = (f"obs_id >= {g0} AND obs_id < {g1} "
                 f"AND mwa_array_configuration = '{p['array']}' "
                 f"AND (projectid = 'G0002' OR calibration = 'True')")
        parts.append(tap_query(f"SELECT {COLS} FROM mwa.observation WHERE {where}"))
    t = pd.concat([x for x in parts if len(x)], ignore_index=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    t.to_parquet(out)
    print(f"{part} {year}: {len(t)} rows")
    return t


def load(part: str) -> pd.DataFrame:
    return pd.concat([fetch(part, y) for y in PARTS[part]["years"]], ignore_index=True)


GOES_DIR = ROOT / "data/quiet/goes"
# NOAA NCEI science-quality XRS flare summaries (xrsf-l2-flsum), GOES-15 for 2013-2015, GOES-18 for 2024-2026.
GOES_FILES = [
    "https://www.ncei.noaa.gov/data/goes-space-environment-monitor/access/science/xrs/goes15/"
    f"xrsf-l2-flsum_science/sci_xrsf-l2-flsum_g15_y{y}_v2-3-0.nc" for y in (2013, 2014, 2015)
] + [
    "https://data.ngdc.noaa.gov/platforms/solar-space-observing-satellites/goes/goes18/l2/data/"
    "xrsf-l2-flsum_science/sci_xrsf-l2-flsum_g18_s20220617_e20261221_v2-2-2.nc",
]


def goes_flares(force: bool = False) -> pd.DataFrame:
    """One row per GOES flare (start, peak, end, class, background) from the NOAA flare summaries.
    A flare without an EVENT_END record ends at the next record after its peak."""
    if GOES_CACHE.exists() and not force:
        return pd.read_parquet(GOES_CACHE)
    import requests
    import xarray as xr
    GOES_DIR.mkdir(parents=True, exist_ok=True)
    rows = []
    for url in GOES_FILES:
        f = GOES_DIR / url.rsplit("/", 1)[1]
        if not f.exists():
            r = requests.get(url, timeout=300)
            r.raise_for_status()
            f.write_bytes(r.content)
        d = xr.open_dataset(f).to_dataframe().reset_index().sort_values("time").reset_index(drop=True)
        d["next_time"] = d.time.shift(-1)
        ev = d[d.status.isin(["EVENT_START", "EVENT_PEAK", "EVENT_END"])]
        for fid, g in ev.groupby("flare_id"):
            pk = g[g.status == "EVENT_PEAK"]
            if not len(pk):
                continue
            st, en = g[g.status == "EVENT_START"], g[g.status == "EVENT_END"]
            rows.append(dict(start=(st.time.min() if len(st) else pk.time.iloc[0]),
                             peak=pk.time.iloc[0],
                             end=(en.time.max() if len(en) else pk.next_time.iloc[0]),
                             goes_class=str(pk.flare_class.iloc[0]),
                             flux=float(pk.xrsb_flux.iloc[0]),
                             background=float(pk.background_flux.iloc[0]),
                             satellite=f.name.split("_")[2]))
    out = pd.DataFrame(rows).sort_values("peak").reset_index(drop=True)
    out["end"] = out.end.clip(upper=out.peak + pd.Timedelta(hours=2))  # a few have no END record
    out.to_parquet(GOES_CACHE)
    return out


def class_to_flux(c: str) -> float:
    """GOES class (e.g. 'C2.7') to 1-8 Å peak flux in W/m^2."""
    m = re.match(r"([ABCMX])([\d.]+)", c or "")
    if not m:
        return np.nan
    return {"A": 1e-8, "B": 1e-7, "C": 1e-6, "M": 1e-5, "X": 1e-4}[m[1]] * float(m[2])


def flux_to_class(f: float) -> str:
    if not np.isfinite(f):
        return ""
    for letter, base in (("X", 1e-4), ("M", 1e-5), ("C", 1e-6), ("B", 1e-7), ("A", 1e-8)):
        if f >= base:
            return f"{letter}{f / base:.1f}"
    return ""


# --- selection ---------------------------------------------------------------

MWA_LON, MWA_LAT, MWA_H = 116.67081524, -26.70331940, 377.83


def sun_geometry(start: pd.Series, duration: pd.Series) -> tuple[np.ndarray, np.ndarray]:
    """Sun hour angle (h, -12..12) and elevation (deg) at mid-observation at the MWA."""
    import astropy.units as u
    from astropy.coordinates import AltAz, EarthLocation, get_sun
    from astropy.time import Time
    loc = EarthLocation(lon=MWA_LON * u.deg, lat=MWA_LAT * u.deg, height=MWA_H * u.m)
    t = Time(list(start.dt.strftime("%Y-%m-%dT%H:%M:%S.%f")), scale="utc") + duration.to_numpy() / 2 * u.s
    sun = get_sun(t)
    lst = t.sidereal_time("apparent", longitude=loc.lon)
    ha = ((lst - sun.ra).wrap_at(180 * u.deg)).hour
    alt = sun.transform_to(AltAz(obstime=t, location=loc)).alt.deg
    return ha, alt


def cal_name(obsname: str) -> str:
    """Calibrator key as in recipe.yaml, from obsnames such as 'HydA_121', 'PKS2356-61',
    'Cal_solar_PicA' or 'GPMJ0715-11_cal_HydA_Ch[...]' (first token that is a known calibrator)."""
    for tok in re.split(r"[_\-\[\]]", re.sub(r"_Ch\[.*", "", obsname)):
        for n in CAL_NAMES:
            if tok.lower() == n.lower() or (n == "PKS2356" and tok.lower() == "pks2356"):
                return n
    return ""


SUN_RE = r"(?i)(?:^sun|_sun_)"  # 'Sun', 'Sun_drift_picketfence', 'Oberoi2025A_Sun_Ch[...]'


def is_sun(d: pd.DataFrame) -> pd.Series:
    """Sun observations of G0002. Phase I: obsname starting with 'Sun' (as the obs_type 'solar' rows of
    André's xlsx). Phase III: 'Oberoi20xxX_Sun_Ch[...]'. Triggered flare observations
    ('YAMAGAWA_SolarTrigger_...') are left out: they are taken because of a flare."""
    return ((d.projectid == "G0002") & d.obsname.str.contains(SUN_RE)
            & ~d.obsname.str.contains("SolarTrigger", case=False))


def usable(d: pd.DataFrame, mode: str) -> pd.Series:
    return ((d.total_archived_data_bytes.fillna(0) > 0) & ~d.deleted_flag.fillna(False).astype(bool)
            & (d["mode"] == mode))


def select_noon(d: pd.DataFrame, mode: str) -> pd.DataFrame:
    s = d[is_sun(d) & usable(d, mode) & (d.dataqualityname == "Good")].copy()
    s["start"] = pd.to_datetime(s.starttime_utc.str.replace("Z", ""))
    s["ha_h"], s["sun_alt"] = sun_geometry(s.start, s.duration)
    s["day"] = s.start.dt.date
    s = s.loc[s.ha_h.abs().groupby(s.day).idxmin()].sort_values("obs_id")
    return s


def pick_calibrators(sun: pd.DataFrame, d: pd.DataFrame, mode: str) -> pd.DataFrame:
    """Nearest archived calibrator with the same channel list (any project with calibration=True, or G0002 calibrator obsname)."""
    c = d[usable(d, mode)].copy()
    c["cal_name"] = c.obsname.map(cal_name)
    flagged = c.calibration.astype(str).str.lower() == "true"
    c = c[(flagged | (c.projectid == "G0002")) & (c.cal_name != "") & ~c.cal_name.isin(EXCLUDED_CAL)]
    c = c[~c.obsname.str.contains(SUN_RE) & ~c.obsname.str.contains("sun$", case=False)]
    out = []
    for _, r in sun.iterrows():
        k = c[c.channel_numbers_csv == r.channel_numbers_csv]
        if not len(k):
            out.append({})
            continue
        dt = (k.obs_id - r.obs_id) / 3600.0
        i = dt.abs().idxmin()
        out.append(dict(cal_obs_id=int(k.obs_id[i]), cal_name=k.cal_name[i] or k.obsname[i],
                        cal_dt_h=round(float(dt[i]), 3),
                        cal_GB=round(float(k.total_archived_data_bytes[i]) / 1e9, 2)))
    cal = pd.DataFrame(out, index=sun.index)
    for col in ("cal_obs_id", "cal_name", "cal_dt_h", "cal_GB"):
        if col not in cal:
            cal[col] = np.nan
    cal["cal_within_24h"] = cal.cal_dt_h.abs() <= MAX_DT_H
    return cal


def goes_activity(sun: pd.DataFrame, flares: pd.DataFrame, pad_h: float = 1.0) -> pd.DataFrame:
    """Largest GOES flare whose start-end overlaps the observation +/- pad_h, and their number."""
    t0 = sun.start - pd.Timedelta(hours=pad_h)
    t1 = sun.start + pd.to_timedelta(sun.duration, unit="s") + pd.Timedelta(hours=pad_h)
    n, peak, bkg = [], [], []
    for a, b in zip(t0, t1):
        f = flares[(flares.start <= b) & (flares.end >= a)]
        n.append(len(f))
        peak.append(f.flux.max() if len(f) else np.nan)
        k = (flares.peak - (a + (b - a) / 2)).abs().idxmin()  # background of the nearest flare in time
        bkg.append(flares.background[k] if abs(flares.peak[k] - a) < pd.Timedelta(hours=24) else np.nan)
    return pd.DataFrame({"goes_n_flares_1h": n, "goes_max_class_1h": [flux_to_class(p) for p in peak],
                         "goes_bkg_class": [flux_to_class(x) for x in bkg],
                         "goes_quiet": [not (p >= 1e-6) for p in peak]}, index=sun.index)


OUT_COLS = ["obs_id", "starttime_utc", "duration", "obsname", "sun_alt", "ha_h", "channel_numbers_csv",
            "total_archived_data_bytes", "int_time", "freq_res", "cal_obs_id", "cal_name", "cal_dt_h",
            "cal_GB", "cal_within_24h", "goes_n_flares_1h", "goes_max_class_1h", "goes_bkg_class", "goes_quiet"]


def build(part: str, flares: pd.DataFrame | None, keep_old: bool = False) -> pd.DataFrame:
    """keep_old: use the Sun scans of quiet_noon_2013_2015.csv (André's xlsx picks) instead of re-selecting."""
    p = PARTS[part]
    d = load(part)
    if keep_old:
        sun = d[d.obs_id.isin(pd.read_csv(OLD_CSV).obs_id)].copy()
        sun["start"] = pd.to_datetime(sun.starttime_utc.str.replace("Z", ""))
        sun["ha_h"], sun["sun_alt"] = sun_geometry(sun.start, sun.duration)
        sun = sun.sort_values("obs_id")
    else:
        sun = select_noon(d, p["mode"])
    sun = sun.join(pick_calibrators(sun, d, p["mode"]))
    if flares is not None:
        sun = sun.join(goes_activity(sun, flares))
    sun["sun_alt"] = sun.sun_alt.round(3)
    sun["ha_h"] = sun.ha_h.round(3)
    cols = [c for c in OUT_COLS if c in sun]
    out = sun[cols].copy()
    out["cal_obs_id"] = out.cal_obs_id.astype("Int64")
    return out


def check_cal(new: pd.DataFrame) -> None:
    """Calibrator pick on the same Sun scans as quiet_noon_2013_2015.csv."""
    old = pd.read_csv(OLD_CSV)
    m = old.merge(new, on="obs_id", suffixes=("_old", "_new"))
    same = m.cal_obs_id_old.fillna(0).astype(int) == m.cal_obs_id_new.fillna(0).astype(int)
    w_old, w_new = m.cal_dt_h_old.abs() <= MAX_DT_H, m.cal_dt_h_new.abs() <= MAX_DT_H
    print(f"{len(m)} scans; same calibrator {same.sum()}; within 24 h old {w_old.sum()} new {w_new.sum()}; "
          f"same among old within 24 h {(same & w_old).sum()}")
    print(m.loc[~same & (w_old | w_new), ["obs_id", "starttime_utc_old", "cal_obs_id_old", "cal_name_old",
          "cal_dt_h_old", "cal_obs_id_new", "cal_name_new", "cal_dt_h_new"]].to_string(index=False))


def check(new: pd.DataFrame) -> None:
    old = pd.read_csv(OLD_CSV)
    o, n = set(old.obs_id), set(new.obs_id)
    print(f"old {len(o)} days, new {len(n)} days, same obs {len(o & n)}")
    print("only old:", sorted(o - n)[:20], "..." if len(o - n) > 20 else "")
    print("only new:", sorted(n - o)[:20], "..." if len(n - o) > 20 else "")
    m = old.merge(new, on="obs_id", suffixes=("_old", "_new"))
    print("max |ha| diff (h):", (m.ha_h_old - m.ha_h_new).abs().max(),
          " max |alt| diff (deg):", (m.sun_alt_old - m.sun_alt_new).abs().max())
    same_cal = (m.cal_obs_id_old.fillna(0).astype(int) == m.cal_obs_id_new.fillna(0).astype(int))
    within = m.cal_dt_h_old.abs() <= MAX_DT_H
    print(f"calibrator same: {same_cal.sum()} / {len(m)}; among old within 24 h: "
          f"{(same_cal & within).sum()} / {within.sum()}")
    diff = m.loc[~same_cal, ["obs_id", "starttime_utc_old", "cal_obs_id_old", "cal_name_old", "cal_dt_h_old",
                             "cal_obs_id_new", "cal_name_new", "cal_dt_h_new"]]
    print(diff.to_string(index=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["fetch", "goes", "build", "check"])
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    if a.cmd == "fetch":
        for part in PARTS:
            for y in PARTS[part]["years"]:
                fetch(part, y, a.force)
    elif a.cmd == "goes":
        f = goes_flares(a.force)
        print(len(f), "flares")
    elif a.cmd == "check":
        check(build("phase1", None))
        check_cal(build("phase1", None, keep_old=True))
    elif a.cmd == "build":
        flares = goes_flares()
        # Phase I keeps the Sun scans of quiet_noon_2013_2015.csv (drive and finished runs use them);
        # only the GOES columns are added, in a side file.
        g = build("phase1", flares, keep_old=True)
        g = g[["obs_id", "starttime_utc", "goes_n_flares_1h", "goes_max_class_1h", "goes_bkg_class", "goes_quiet"]]
        g.to_csv(ROOT / "configs/quiet/quiet_noon_2013_2015_goes.csv", index=False)
        print("quiet_noon_2013_2015_goes.csv", len(g), "days,", int(g.goes_quiet.sum()), "GOES-quiet")
        out = build("phase3", flares)
        out.to_csv(ROOT / "configs/quiet/quiet_noon_phase3_2024_2026.csv", index=False)
        print("quiet_noon_phase3_2024_2026.csv", len(out), "days,", int(out.goes_quiet.sum()), "GOES-quiet")
