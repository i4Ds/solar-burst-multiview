"""Per-observation values derived from the data, never set by hand.

    python -m qs.derive <obsid_dir>       -> <obsid_dir>/derive.json

For every pair MS in <obsid_dir>/raw:
  - time samples, the interior P-AIRCARS time range (first sample rounded up,
    last rounded down to the second) and the image time resolution (its length);
  - time and frequency resolution, and whether the HISTORY shows Birli --no-rfi;
  - channel frequencies.
For the observation:
  - pointing (metafits RA/Dec, azimuth, elevation), mid-scan time, date directory;
  - Sun RA/Dec (GCRS, apparent from the MWA) at mid-scan, and the solar P-angle;
  - reference tile: the first of recipe.refant_order that is present, not flagged
    in the metafits and not fully flagged in the MS.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

MWA = dict(lat=-26.703319, lon=116.67081, height=377.0)
MJD_UNIX = 40587.0
MARGIN_S = 1.5  # recipe paircars.trange_margin_s
QUACK_S = 4.0   # P-AIRCARS quack (master_flow.py: quack_timestamps = int(4.0 / timeres)); recipe paircars.quack_s


def _casa_time_to_dt(t: float) -> datetime:
    # MS TIME is MJD seconds (UTC).
    return datetime(1858, 11, 17, tzinfo=timezone.utc) + timedelta(seconds=float(t))


def _ceil_s(dt: datetime) -> datetime:
    r = dt.replace(microsecond=0)
    return r if r == dt else r + timedelta(seconds=1)


def _floor_s(dt: datetime) -> datetime:
    return dt.replace(microsecond=0)


def _p_fmt(dt: datetime) -> str:
    return dt.strftime("%Y/%m/%d/%H:%M:%S")


def ms_info(ms: Path) -> dict:
    from casacore.tables import table

    t = table(str(ms), ack=False)
    times = np.unique(t.getcol("TIME"))
    flag_ant = {}
    a1 = t.getcol("ANTENNA1")
    # Fraction flagged per antenna from a sample of rows (full FLAG of a 0.5 s / 40 kHz
    # MS is large; every 50th row is enough to see a dead tile).
    rows = np.arange(0, t.nrows(), 50)
    fl = np.array([t.getcell("FLAG", int(r)).all() for r in rows])
    for ant in np.unique(a1[rows]):
        flag_ant[int(ant)] = float(fl[a1[rows] == ant].mean())
    t.close()
    spw = table(str(ms / "SPECTRAL_WINDOW"), ack=False)
    freqs = spw.getcol("CHAN_FREQ")[0]
    spw.close()
    ant = table(str(ms / "ANTENNA"), ack=False)
    names = list(ant.getcol("NAME"))
    ant.close()
    hist = ""
    try:
        h = table(str(ms / "HISTORY"), ack=False)
        for r in range(h.nrows()):
            for col in ("APPLICATION", "CLI_COMMAND", "APP_PARAMS", "MESSAGE"):
                if col in h.colnames():
                    v = h.getcell(col, r)
                    hist += " " + (" ".join(map(str, v)) if isinstance(v, (list, tuple, np.ndarray)) else str(v))
        h.close()
    except Exception:  # noqa: BLE001
        pass
    dts = np.diff(times)
    t0, t1 = _casa_time_to_dt(times[0]), _casa_time_to_dt(times[-1])
    # P-AIRCARS splits the target with a quack of QUACK_S at each end; a --timerange that
    # reaches past the split MS gives no images (1 and 4 December 2015). Stay inside it.
    # Margin measured on the P-AIRCARS split of 1 December 2015: raw samples 03:48:49.25-03:53:39.75,
    # split 03:48:54.5-03:53:34.5 (5.25 s each end); quack 4 s + margin 1.5 s keeps TRANGE inside.
    edge = timedelta(seconds=QUACK_S + MARGIN_S)
    lo, hi = _ceil_s(t0 + edge), _floor_s(t1 - edge)
    return {
        "n_times": int(len(times)),
        "t_first": t0.isoformat(),
        "t_last": t1.isoformat(),
        "int_s": float(np.median(dts)) if len(dts) else None,
        "trange": f"{_p_fmt(lo)}~{_p_fmt(hi)}",
        "tres_s": int((hi - lo).total_seconds()),
        "chan_khz": float(np.median(np.diff(freqs)) / 1e3) if len(freqs) > 1 else None,
        "freq_mhz": [float(f / 1e6) for f in freqs],
        "no_rfi": bool(re.search(r"--no-rfi|no_rfi\s*=\s*true", hist, re.I)),
        "history": hist.strip()[:400],
        "birli": "birli" in hist.lower(),
        "antennas": names,
        "ant_flagged": {names[k]: v for k, v in flag_ant.items() if k < len(names)},
    }


def metafits_info(mf: Path) -> dict:
    from astropy.io import fits

    with fits.open(mf) as h:
        hd = h[0].header
        tiles = h[1].data
        flagged = sorted({str(n) for n, f in zip(tiles["TileName"], tiles["Flag"]) if f})
        start = datetime.fromisoformat(hd["DATE-OBS"]).replace(tzinfo=timezone.utc)
        return {
            "ra_deg": float(hd["RA"]), "dec_deg": float(hd["DEC"]),
            "ra_phase_deg": float(hd.get("RAPHASE", hd["RA"])), "dec_phase_deg": float(hd.get("DECPHASE", hd["DEC"])),
            "az_deg": float(hd["AZIMUTH"]), "alt_deg": float(hd["ALTITUDE"]),
            "start": start.isoformat(), "exposure_s": float(hd["EXPOSURE"]),
            "inttime_s": float(hd["INTTIME"]), "finechan_khz": float(hd["FINECHAN"]),
            "channels": [int(c) for c in str(hd["CHANNELS"]).split(",")],
            "tiles_flagged": [f"Tile{int(n):03d}" if str(n).isdigit() else str(n) for n in flagged],
            "obsname": str(hd.get("FILENAME", "")),
        }


def sun_info(mid: datetime) -> dict:
    from astropy import units as u
    from astropy.coordinates import EarthLocation, get_body
    from astropy.time import Time

    t = Time(mid)
    loc = EarthLocation(lat=MWA["lat"] * u.deg, lon=MWA["lon"] * u.deg, height=MWA["height"] * u.m)
    # Geocentric/topocentric apparent position (GCRS), as in the MS phase centre. Not ICRS:
    # that frame is barycentric and puts the Sun degrees away (see solarburst.maps.radec_to_hpc).
    s = get_body("sun", t, location=loc)
    try:
        from sunpy.coordinates import sun as ssun
        p = float(ssun.P(t).to_value(u.deg))
        r = float(ssun.angular_radius(t).to_value(u.arcsec))
    except Exception:  # noqa: BLE001
        p, r = float("nan"), float("nan")
    return {"ra_deg": float(s.ra.deg) % 360, "dec_deg": float(s.dec.deg),
            "radec": s.to_string("hmsdms", sep=":", precision=2),
            "p_angle_deg": p, "radius_arcsec": r}


def pick_refant(order: list[str], ms: dict, meta: dict) -> str | None:
    names = set(ms["antennas"])
    for a in order:
        if a in names and a not in meta["tiles_flagged"] and ms["ant_flagged"].get(a, 0.0) < 0.9:
            return a
    good = [n for n in ms["antennas"] if n not in meta["tiles_flagged"] and ms["ant_flagged"].get(n, 0) < 0.9]
    return good[0] if good else None


def derive(odir: Path, refant_order: list[str], want_time_s: float, want_chan_khz: float) -> dict:
    raw = odir / "raw"
    obsid = odir.name
    mf = raw / f"{obsid}.metafits"
    meta = metafits_info(mf)
    pairs = {}
    for ms in sorted(raw.glob(f"{obsid}_ch*.ms")):
        pair = ms.name.split("_ch")[1].rsplit(".ms", 1)[0]
        info = ms_info(ms)
        ok_t = info["int_s"] is not None and abs(info["int_s"] - want_time_s) <= 0.01 * want_time_s
        ok_f = info["chan_khz"] is not None and abs(info["chan_khz"] - want_chan_khz) <= 0.01 * want_chan_khz
        info["resolution_ok"] = bool(ok_t and ok_f)
        info["refant"] = pick_refant(refant_order, info, meta)
        info["ms"] = str(ms)
        info.pop("antennas")
        pairs[pair] = info
    if not pairs:
        raise SystemExit(f"no pair MS in {raw}")
    first = min(datetime.fromisoformat(p["t_first"]) for p in pairs.values())
    last = max(datetime.fromisoformat(p["t_last"]) for p in pairs.values())
    mid = first + (last - first) / 2
    out = {
        "obsid": obsid,
        "metafits": str(mf),
        "pointing": meta,
        "mid": mid.isoformat(),
        "datedir": first.strftime("%Y%m%d"),
        "sun": sun_info(mid),
        "pairs": pairs,
    }
    return out


def main(argv: list[str] | None = None) -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from qs.common import recipe

    argv = argv if argv is not None else sys.argv[1:]
    odir = Path(argv[0])
    r = recipe()
    global QUACK_S, MARGIN_S
    QUACK_S = float(r["paircars"].get("quack_s", QUACK_S))
    MARGIN_S = float(r["paircars"].get("trange_margin_s", MARGIN_S))
    d = derive(odir, r["refant_order"], r["data"]["time_res_s"], r["data"]["freq_res_khz"])
    (odir / "derive.json").write_text(json.dumps(d, indent=1))
    bad = [p for p, i in d["pairs"].items() if not (i["resolution_ok"] and (i["no_rfi"] or not r["data"]["require_no_rfi"]))]
    print(f"DERIVE_OK {odir.name} pairs={len(d['pairs'])} bad={bad}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
