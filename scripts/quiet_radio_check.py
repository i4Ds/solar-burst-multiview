#!/usr/bin/env python
"""Radio check of the quiet noon days with the Learmonth solar spectrograph (25-180 MHz, 3 s).

Learmonth (114.1 E) is 2.5 deg west of the MWA: same local noon. Files: Bureau of Meteorology
World Data Centre, one .srs file per UT day, sunrise to sunset (about 13 MB).

    python scripts/quiet_radio_check.py fetch      # .srs files for the GOES-quiet days -> data/quiet/learmonth/
    python scripts/quiet_radio_check.py measure    # burst numbers per day -> configs/quiet/*_radio.csv
    python scripts/quiet_radio_check.py figure     # overview figures -> figures/quiet_radio/
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRS_DIR = ROOT / "data/quiet/learmonth"
SRS_URL = "https://downloads.sws.bom.gov.au/wdc/wdc_spec/data/learmonth/raw/{yy}/LM{yy}{mm}{dd}.srs"
REC = 826            # bytes per sweep: 24 header + 2 x 401 channels
NCH = 401
FREQ = np.concatenate([np.linspace(25, 75, NCH), np.linspace(75, 180, NCH)])  # MHz, band A then B


def srs_path(day: pd.Timestamp) -> Path:
    return SRS_DIR / f"LM{day:%y%m%d}.srs"


def fetch_day(day: pd.Timestamp) -> Path | None:
    """Download one day's file if missing (curl: time limit, stall abort, retries; the server is slow
    and Python downloads hung). None if the archive has no file for that day."""
    import subprocess
    p = srs_path(day)
    if p.exists():
        return p
    p.parent.mkdir(parents=True, exist_ok=True)
    url = SRS_URL.format(yy=f"{day:%y}", mm=f"{day:%m}", dd=f"{day:%d}")
    tmp = p.with_suffix(".part")
    for _ in range(3):
        r = subprocess.run(["curl", "-s", "-f", "--max-time", "600", "--speed-limit", "5000", "--speed-time", "60",
                            "-o", str(tmp), "-w", "%{http_code}", url], capture_output=True, text=True)
        if r.stdout.strip() == "404":
            tmp.unlink(missing_ok=True)
            return None
        if r.returncode == 0:
            tmp.rename(p)
            return p
    tmp.unlink(missing_ok=True)
    print("failed", url)
    return None


def read_srs(path: Path) -> tuple[pd.DatetimeIndex, np.ndarray]:
    """Times (UT) and spectra (n_sweeps x 802, raw 0-255 counts, band A 25-75 then B 75-180 MHz), time-sorted."""
    b = np.fromfile(path, dtype=np.uint8)
    r = b[: len(b) // REC * REC].reshape(-1, REC)
    h = r[:, :6].astype(int)
    t = pd.to_datetime(dict(year=2000 + h[:, 0], month=h[:, 1], day=h[:, 2],
                            hour=h[:, 3], minute=h[:, 4], second=h[:, 5]), errors="coerce")
    spec = np.concatenate([r[:, 24:24 + NCH], r[:, 24 + NCH:24 + 2 * NCH]], axis=1).astype(float)
    ok = t.notna().to_numpy()
    t, spec = pd.DatetimeIndex(t[ok]), spec[ok]
    o = np.argsort(t.values, kind="stable")
    t, spec = t[o], spec[o]
    keep = ~t.duplicated()
    return t[keep], spec[keep]


def window(path: Path, t0: pd.Timestamp, t1: pd.Timestamp) -> tuple[pd.DatetimeIndex, np.ndarray]:
    t, s = read_srs(path)
    m = (t >= t0) & (t <= t1)
    return t[m], s[m]


BANDS = {"A": slice(0, NCH), "B": slice(NCH, 2 * NCH)}  # 25-75, 75-180 MHz
RUN = 101          # running median length, sweeps (about 5 min)
NSIG = 4.0         # a pixel is bright if above its channel's running median by NSIG robust sigma
RFI_FRAC = 0.03    # a channel that is bright more than this fraction of the time is interference
BURST_FRAC = 0.30  # a sweep is a burst sweep if this fraction of a band's clean channels is bright
MIN_RUN = 2       # sweeps (6 s)
DROP_PAD = 5      # sweeps (15 s) around a receiver dropout that cannot count as a burst
STEP = 3.0         # receiver level jump (counts, band median) that splits the running median


def level_steps(spec: np.ndarray, bands: dict | None = None) -> np.ndarray:
    """Segment id per sweep; a new segment starts at a receiver level jump (every band's median level
    changes by more than STEP, in the same direction, between the 20 sweeps before and after)."""
    bands = bands or BANDS
    with np.errstate(all="ignore"):
        lev = np.stack([np.nanmedian(spec[:, b], axis=1) for b in bands.values()], axis=1)
    lev = pd.DataFrame(lev).ffill().bfill().to_numpy()
    n, k = len(lev), 20
    seg = np.zeros(n, int)
    i = k
    while i < n - k:
        dd = np.median(lev[i:i + k], axis=0) - np.median(lev[i - k:i], axis=0)
        if np.all(np.abs(dd) > STEP) and np.all(np.sign(dd) == np.sign(dd[0])):
            j = i + int(np.argmax(np.abs(np.diff(lev[i - 3:i + 4, 0])))) - 3 + 1  # sharpest point near i
            seg[j:] += 1
            i = j + k
        else:
            i += 1
    return seg


def bright_pixels(spec: np.ndarray, bands: dict | None = None) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Bright map (sweeps x channels), clean-channel mask and dark map: per-channel running median
    within receiver-level segments, robust sigma from the residual. NaN (no data) is never bright or
    dark; a channel needs data in half the sweeps to be clean."""
    seg = level_steps(spec, bands)
    res = np.full_like(spec, np.nan)
    for g in np.unique(seg):
        m = seg == g
        res[m] = spec[m] - pd.DataFrame(spec[m]).rolling(RUN, center=True, min_periods=10).median().to_numpy()
    with np.errstate(all="ignore"):
        sig = 1.4826 * np.nanmedian(np.abs(res - np.nanmedian(res, axis=0)), axis=0)
        sig = np.where(~(sig >= 0.5), 0.5, sig)  # counts are integers: floor the noise
        bright = res > NSIG * sig
        dark = res < -NSIG * sig
        clean = ((bright.mean(axis=0) < RFI_FRAC) & (sig < 3 * np.nanmedian(sig))
                 & (np.isfinite(spec).mean(axis=0) > 0.5))
    return bright & clean, clean, dark & clean


def burst_series(spec: np.ndarray, bands: dict | None = None) -> pd.DataFrame:
    """Per band and sweep: fraction of clean channels with data that are bright ('frac_') or dark
    ('dark_', receiver dropouts)."""
    bands = bands or BANDS
    bright, clean, dark = bright_pixels(spec, bands)
    fin = np.isfinite(spec) & clean
    out = {}
    for k, b in bands.items():
        n = np.maximum(fin[:, b].sum(1), 1)
        ok = fin[:, b].sum(1) >= 0.5 * max(clean[b].sum(), 1)   # a band with most channels missing: no vote
        out[f"frac_{k}"] = np.where(ok, bright[:, b].sum(1) / n, 0.0)
        out[f"dark_{k}"] = np.where(ok, dark[:, b].sum(1) / n, 0.0)
    return pd.DataFrame(out)


def burst_numbers(t: pd.DatetimeIndex, s: np.ndarray, bands: dict, start: pd.Timestamp, duration: float,
                  prefix: str, dt: float = 3.0) -> dict:
    """Burst numbers around one MWA scan. '_scan' = scan +/- 10 min, '_1h' = the whole window.
    A burst = at least MIN_RUN consecutive sweeps where a band has more than BURST_FRAC of its clean
    channels bright; single-sweep spikes are mostly interference."""
    have = np.isfinite(s).any(axis=1)
    if have.sum() < 200:
        return {f"{prefix}_sweeps": int(have.sum())}
    f = burst_series(s, bands)
    burst = (f.filter(like="frac_").max(axis=1) > BURST_FRAC).to_numpy()
    # receiver dropouts: many channels far below normal; the recovery looks like a burst, so a burst
    # sweep within DROP_PAD sweeps of a dropout sweep does not count
    drop = (f.filter(like="dark_").max(axis=1) > BURST_FRAC).to_numpy()
    if drop.any():
        near_drop = pd.Series(drop.astype(int)).rolling(2 * DROP_PAD + 1, center=True, min_periods=1).max().to_numpy() > 0
        burst = burst & ~near_drop
    e = np.diff(np.concatenate([[0], burst.astype(int), [0]]))
    keep = np.zeros_like(burst)
    for a0, a1 in zip(np.flatnonzero(e == 1), np.flatnonzero(e == -1)):
        if a1 - a0 >= MIN_RUN:
            keep[a0:a1] = True
    burst = keep
    near = np.asarray((t >= start - pd.Timedelta(minutes=10)) & (t <= start + pd.Timedelta(seconds=duration + 600)))

    def n_runs(x):
        return int(np.sum(np.diff(np.concatenate([[0], x.astype(int)])) == 1))
    return {f"{prefix}_sweeps": int(have.sum()), f"{prefix}_cover_1h": round(have.sum() * dt / (duration + 7200), 2),
            f"{prefix}_bursts_1h": n_runs(burst), f"{prefix}_burst_min_1h": round(burst.sum() * dt / 60, 1),
            f"{prefix}_bursts_scan": n_runs(burst[near]), f"{prefix}_burst_min_scan": round(burst[near].sum() * dt / 60, 1)}


def measure_scan(path: Path, start: pd.Timestamp, duration: float, pad_h: float = 1.0) -> dict:
    """Learmonth burst numbers around one MWA scan (columns lm_*)."""
    t, s = window(path, start - pd.Timedelta(hours=pad_h), start + pd.Timedelta(seconds=duration + 3600 * pad_h))
    return burst_numbers(t, s, BANDS, start, duration, "lm")


# --- e-Callisto, Australia-ASSA (2024-2026) ---------------------------------------------------------

CAL_DIR = ROOT / "data/quiet/callisto"
CAL_URL = "http://soleil80.cs.technik.fhnw.ch/solarradio/data/2002-20yy_Callisto/{d:%Y/%m/%d}/"
ASSA_CODES = {"62": "low", "56": "high"}   # 15-88 MHz and 108-377 MHz, 0.5 s, 15-min files


def assa_files(day: pd.Timestamp) -> list[str]:
    """ASSA file names of one day (directory listing, cached)."""
    import re as _re
    import subprocess
    idx = CAL_DIR / "index" / f"{day:%Y%m%d}.txt"
    if not idx.exists():
        r = subprocess.run(["curl", "-s", "-f", "--max-time", "120", CAL_URL.format(d=day)], capture_output=True, text=True)
        if r.returncode != 0:
            return []
        names = sorted(set(_re.findall(r"Australia-ASSA_\d{8}_\d{6}_\d{2}\.fit\.gz", r.stdout)))
        idx.parent.mkdir(parents=True, exist_ok=True)
        idx.write_text("\n".join(names))
    return [x for x in idx.read_text().split("\n") if x]


def assa_window(t0: pd.Timestamp, t1: pd.Timestamp, fetch: bool = True) -> tuple[pd.DatetimeIndex, np.ndarray, dict]:
    """ASSA low and high band on a 3 s grid from t0 to t1 (mean of 6 samples), NaN where no data.
    Channels in increasing frequency, low band then high band."""
    import subprocess
    from astropy.io import fits
    grid = pd.date_range(t0.floor("3s"), t1, freq="3s")
    blocks, freqs = [], []
    for code in ASSA_CODES:
        block, fr = np.full((len(grid), 400), np.nan), None
        for day in sorted({t0.normalize(), t1.normalize()}):
            for name in assa_files(day):
                if not name.endswith(f"_{code}.fit.gz"):
                    continue
                fstart = pd.to_datetime(name.split("_")[1] + name.split("_")[2], format="%Y%m%d%H%M%S")
                if fstart > t1 or fstart + pd.Timedelta(minutes=15) < t0:
                    continue
                p = CAL_DIR / name
                if not p.exists():
                    if not fetch:
                        continue
                    subprocess.run(["curl", "-s", "-f", "--max-time", "120", "-o", str(p),
                                    CAL_URL.format(d=day) + name], capture_output=True)
                    if not p.exists():
                        continue
                try:
                    h = fits.open(p)
                    d = h[0].data.astype(float)                 # (freq, time)
                    f = np.asarray(h[1].data["FREQUENCY"][0], float)
                    tt = np.asarray(h[1].data["TIME"][0], float)
                    t_obs = pd.Timestamp(h[0].header["DATE-OBS"].replace("/", "-") + " " + h[0].header["TIME-OBS"])
                except Exception as err:  # a damaged file: skip it
                    print("bad", name, err)
                    continue
                o = np.argsort(f)
                d, f = d[o], f[o]
                if fr is None:
                    fr = f
                times = t_obs + pd.to_timedelta(tt - tt[0], unit="s")
                k = ((times - grid[0]) / pd.Timedelta("3s")).astype(int)
                ok = (k >= 0) & (k < len(grid))
                if ok.any():
                    df = pd.DataFrame(d[:, ok].T).groupby(k[ok]).mean()
                    block[df.index.to_numpy()] = df.to_numpy()
        blocks.append(block)
        freqs.append(fr if fr is not None else np.full(400, np.nan))
    s = np.concatenate(blocks, axis=1)
    bands = {"low": slice(0, 400), "high": slice(400, 800)}
    return grid, s, dict(bands=bands, freq=np.concatenate(freqs))


def measure_assa(start: pd.Timestamp, duration: float, pad_h: float = 1.0, fetch: bool = True) -> dict:
    """ASSA burst numbers around one MWA scan (columns assa_*)."""
    t, s, meta = assa_window(start - pd.Timedelta(hours=pad_h),
                             start + pd.Timedelta(seconds=duration + 3600 * pad_h), fetch)
    return burst_numbers(t, s, meta["bands"], start, duration, "assa")


LISTS = {
    "phase1": (ROOT / "configs/quiet/quiet_noon_2013_2015_goes.csv", ROOT / "configs/quiet/quiet_noon_2013_2015.csv"),
    "phase3": (ROOT / "configs/quiet/quiet_noon_phase3_2024_2026.csv", None),
}


def noon_days() -> pd.DataFrame:
    """All noon scans of both lists with start, duration and GOES status."""
    out = []
    for part, (goes, base) in LISTS.items():
        d = pd.read_csv(goes)
        if base is not None:
            d = d.merge(pd.read_csv(base)[["obs_id", "duration"]], on="obs_id")
        d["part"] = part
        out.append(d[["obs_id", "starttime_utc", "duration", "goes_quiet", "goes_max_class_1h", "part"]])
    d = pd.concat(out, ignore_index=True)
    d["start"] = pd.to_datetime(d.starttime_utc.str.replace("Z", ""))
    return d


def selected(n_flare: int = 40) -> pd.DataFrame:
    """Every GOES-quiet day, plus n_flare flare days spread over the years (to test the method)."""
    d = noon_days()
    flare = d[~d.goes_quiet]
    return pd.concat([d[d.goes_quiet], flare.iloc[np.linspace(0, len(flare) - 1, n_flare).astype(int)]]).sort_values("start")


def fetch_all(workers: int = 3) -> None:
    """Learmonth files for the selected days."""
    from concurrent.futures import ThreadPoolExecutor
    todo = sorted(set(selected().start.dt.normalize()))
    with ThreadPoolExecutor(workers) as ex:
        got = list(ex.map(fetch_day, todo))
    missing = [f"{t:%Y-%m-%d}" for t, p in zip(todo, got) if p is None]
    print(f"{len(todo)} days, {len(todo) - len(missing)} files, missing {len(missing)}: {missing[:30]}")


RADIO_CSV = ROOT / "configs/quiet/quiet_noon_radio.csv"

# Visual check (23 Dec 2026) of every GOES-quiet scan flagged with a burst within 10 min, spectrum
# +/- 30 min: 'burst' = clear solar burst (broadband or drifting); 'doubtful' = interference or a data gap.
REVIEW = {
    "2013-11-05": "burst", "2013-11-19": "burst", "2013-11-20": "doubtful", "2014-10-11": "doubtful",
    "2015-03-30": "burst", "2015-04-16": "doubtful", "2015-05-14": "burst", "2015-09-16": "burst",
    "2015-09-25": "burst", "2015-10-01": "burst", "2024-11-26": "doubtful", "2024-11-28": "burst",
    "2025-01-18": "burst", "2025-01-23": "burst", "2025-02-10": "burst", "2025-02-28": "burst",
    "2025-03-04": "doubtful", "2025-03-07": "burst", "2025-03-08": "doubtful", "2025-08-07": "burst",
    "2025-10-20": "doubtful", "2025-10-30": "burst", "2025-11-04": "burst", "2025-11-14": "burst",
    "2025-12-04": "burst", "2026-01-06": "doubtful", "2026-01-12": "burst", "2026-07-28": "burst",
}
FIG_DIR = ROOT / "figures/quiet_radio"


def measure_all(workers: int = 4) -> pd.DataFrame:
    """Burst numbers for the selected scans: Learmonth where its file is on disk, ASSA for 2024-2026.
    radio_quiet_1h: no burst within +/- 1 h in any instrument that has data; radio_quiet_scan: none
    within the scan +/- 10 min. Both need at least one instrument covering most of the window."""
    from concurrent.futures import ThreadPoolExecutor

    def one(r):
        p = srs_path(r.start.normalize())
        m = measure_scan(p, r.start, r.duration) if p.exists() else dict(lm_sweeps=0)
        if r.part == "phase3":
            m.update(measure_assa(r.start, r.duration))
        return dict(obs_id=r.obs_id, starttime_utc=r.starttime_utc, part=r.part, goes_quiet=r.goes_quiet,
                    goes_max_class_1h=r.goes_max_class_1h, **m)
    sel = selected()
    with ThreadPoolExecutor(workers) as ex:
        d = pd.DataFrame(list(ex.map(one, [r for _, r in sel.iterrows()])))
    for k in ("lm", "assa"):
        if f"{k}_cover_1h" not in d:
            d[f"{k}_cover_1h"] = np.nan
        d[f"{k}_have"] = d[f"{k}_cover_1h"].fillna(0) >= 0.8
    have = d.lm_have | d.assa_have
    for w in ("1h", "scan"):
        n = sum(d[f"{k}_bursts_{w}"].where(d[f"{k}_have"], 0).fillna(0) for k in ("lm", "assa"))
        d[f"radio_quiet_{w}"] = np.where(have, n == 0, pd.NA)
    d["radio_review"] = d.starttime_utc.str[:10].map(REVIEW).where(d.goes_quiet & (d.radio_quiet_scan == False))
    # final call for the scan: quiet unless a reviewed burst (a flagged but doubtful day counts as quiet)
    d["radio_quiet_scan_final"] = np.where(have, (d.radio_quiet_scan == True) | (d.radio_review == "doubtful"), pd.NA)
    d.to_csv(RADIO_CSV, index=False)
    return d


def summary(d: pd.DataFrame) -> None:
    d = d.copy()
    d["year"] = d.starttime_utc.str[:4]
    d["have"] = d.lm_have | d.assa_have
    g = d.groupby(["year", "goes_quiet"]).agg(
        days=("obs_id", "size"), radio_data=("have", "sum"), lm=("lm_have", "sum"), assa=("assa_have", "sum"),
        quiet_1h=("radio_quiet_1h", lambda x: (x == True).sum()),
        quiet_scan=("radio_quiet_scan", lambda x: (x == True).sum()))
    print(g.to_string())


def panel(ax, start: pd.Timestamp, duration: float, title: str, pad_h: float = 1.0) -> None:
    """Learmonth spectrum around one scan, each channel minus its median (counts)."""
    import matplotlib.dates as mdates
    t, s = window(srs_path(start.normalize()), start - pd.Timedelta(hours=pad_h),
                  start + pd.Timedelta(seconds=duration + 3600 * pad_h))
    ax.pcolormesh(t, FREQ, (s - np.median(s, axis=0)).T, vmin=-3, vmax=15, cmap="magma",
                  shading="auto", rasterized=True)
    ax.axvline(start, color="c", lw=0.8)
    ax.axvline(start + pd.Timedelta(seconds=duration), color="c", lw=0.8)
    ax.set_title(title, fontsize=8)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    ax.tick_params(labelsize=7)


def figure_grid(rows: pd.DataFrame, out: Path, title: str, ncol: int = 3) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    n = len(rows)
    nrow = int(np.ceil(n / ncol))
    fig, axs = plt.subplots(nrow, ncol, figsize=(4 * ncol, 2.2 * nrow), squeeze=False)
    for ax, (_, r) in zip(axs.flat, rows.iterrows()):
        st = pd.Timestamp(r.starttime_utc.replace("Z", ""))
        dur = noon_days().set_index("obs_id").duration[r.obs_id]
        panel(ax, st, dur, f"{st:%d %b %Y}  GOES {r.goes_max_class_1h if isinstance(r.goes_max_class_1h, str) else 'none'}"
                           f"  bursts {int(r.lm_bursts_1h)}")
    for ax in axs.flat[n:]:
        ax.axis("off")
    for ax in axs[:, 0]:
        ax.set_ylabel("MHz", fontsize=7)
    fig.suptitle(title, fontsize=10)
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out)
    plt.close(fig)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["fetch", "measure"])
    a = ap.parse_args()
    if a.cmd == "fetch":
        fetch_all()
    elif a.cmd == "measure":
        summary(measure_all())
