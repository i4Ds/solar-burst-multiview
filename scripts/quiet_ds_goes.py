"""GOES X-ray light curve and MWA dynamic spectrum of one quiet-Sun observation.

The dynamic spectrum is P-AIRCARS's own (pipeline/mwa_make_ds.py): normalised
cross-correlations on the three shortest baselines, scaled to solar flux density
with its receiver and ground-pickup models (non-imaging method, Oberoi et al.
2017). P-AIRCARS writes one file per coarse channel, <target>/dynamic_spectra/
freq_<MHz>MHz_time_<t>_ds.npy: [freqs MHz, times MJD s, time strings, T_B K,
flux SFU, flags]. This script joins all channels of the observation.

GOES: NOAA science files of the GOES satellite of that time (GOES-15 for
2013-2015), 1-minute averages for the day around the scan and 2 s irradiances
during the scan, through sunpy Fido.

Figure (SVG with real text, PNG):
  1. GOES 1-8 A and 0.5-4 A, +-4 h around the scan, scan shaded, flare classes.
  2. GOES during the scan (2 s).
  3. MWA dynamic spectrum, flux density, every coarse-channel pair in an equal
     band labelled with its frequencies (the 24 channels are spread over
     80-240 MHz in 12 groups; a linear frequency axis would be mostly empty).
  4. MWA light curves: per band, the median over its channels of each channel's flux
     over its scan median (robust to one channel with interference).

  python scripts/quiet_ds_goes.py <obsid> <ds folder or glob> <out_stem> [--goes <dir>]

GOES-15 is the satellite of the whole catalogue (2013-2015).
"""
from __future__ import annotations

import argparse
import glob
import re
import time
from datetime import datetime, timedelta
from pathlib import Path

import h5py
import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LogNorm  # noqa: E402

plt.rcParams.update({"svg.fonttype": "none", "font.size": 9})
MJD0 = datetime(1858, 11, 17)
J2000 = datetime(2000, 1, 1, 12)
BANDS = [(70, 100), (100, 150), (150, 200), (200, 250)]  # MHz, as the main figure


def load_ds(ds: str):
    """All per-channel files of one observation, sorted by frequency. `ds` is a folder
    (searched recursively) or a glob pattern of the *_ds.npy files."""
    pat = ds if any(ch in ds for ch in "*?[") else str(Path(ds) / "**" / "freq_*_ds.npy")
    out = []
    for f in sorted(glob.glob(pat, recursive=True)):
        d = np.load(f, allow_pickle=True)
        fr = np.asarray(d[0], float)
        t = np.array([MJD0 + timedelta(seconds=float(s)) for s in d[1]])
        s = np.asarray(d[4], float)
        s[np.asarray(d[5], bool)] = np.nan
        out.append((fr, t, s))
    out.sort(key=lambda x: x[0][0])
    return out


def pairs(chans):
    """Group adjacent coarse channels (gap < 2 MHz) into the observation's pairs."""
    groups, cur = [], [chans[0]]
    for c in chans[1:]:
        if c[0][0] - cur[-1][0][-1] < 2.0:
            cur.append(c)
        else:
            groups.append(cur)
            cur = [c]
    groups.append(cur)
    return groups


def goes_series(goes_dir: Path, days: list[str], kind: str):
    """(times, 0.5-4 A, 1-8 A) from NOAA GOES-15 science files of these days; kind avg1m or irrad."""
    parts = [x for x in (_goes_day(goes_dir, d, kind) for d in days) if x is not None]
    if not parts:
        return None
    return tuple(np.concatenate([x[i] for x in parts]) for i in range(3))


def _goes_day(goes_dir: Path, day: str, kind: str):
    pat = {"avg1m": "*xrsf-l2-avg1m*", "irrad": "*gxrs-l2-irrad*"}[kind]
    fs = sorted(goes_dir.glob(f"{pat}d{day}*.nc"))
    if not fs:
        return None
    with h5py.File(fs[0]) as h:
        t = h["time"][:]
        units = h["time"].attrs.get("units", b"seconds since 2000-01-01 12:00:00")
        units = units.decode() if isinstance(units, bytes) else str(units)
        m = re.search(r"since (\d{4}-\d\d-\d\d)[ T](\d\d:\d\d:\d\d)", units)
        t0 = datetime.fromisoformat(f"{m.group(1)}T{m.group(2)}") if m else J2000
        a, b = (h["xrsa_flux"][:], h["xrsb_flux"][:]) if kind == "avg1m" else (h["a_flux"][:], h["b_flux"][:])
    tt = np.array([t0 + timedelta(seconds=float(s)) for s in t])
    a = np.where(a > 0, a, np.nan)
    b = np.where(b > 0, b, np.nan)
    return tt, a, b


def context_days(t0: datetime, t1: datetime) -> list[str]:
    """The days the +-4 h GOES window touches."""
    a, b = (t0 - timedelta(hours=4)).date(), (t1 + timedelta(hours=4)).date()
    return sorted({a.strftime("%Y%m%d"), b.strftime("%Y%m%d"), t0.strftime("%Y%m%d")})


def fetch_goes(days: list[str], goes_dir: Path) -> None:
    from sunpy.net import Fido, attrs as a
    goes_dir.mkdir(parents=True, exist_ok=True)
    for d in days:
        if list(goes_dir.glob(f"*avg1m*d{d}*.nc")):
            continue
        tr = a.Time(f"{d[:4]}-{d[4:6]}-{d[6:]} 00:00", f"{d[:4]}-{d[4:6]}-{d[6:]} 23:59")
        for res in ("avg1m", "flx1s"):
            for attempt in range(5):          # NOAA's archive answers 503 now and then
                try:
                    r = Fido.search(tr, a.Instrument.xrs, a.goes.SatelliteNumber(15), a.Resolution(res))
                    got = Fido.fetch(r, path=str(goes_dir / "{file}"), progress=False)
                    if not got.errors:
                        break
                except Exception as e:  # noqa: BLE001
                    print(f"GOES {d} {res}: {type(e).__name__}: {e}")
                time.sleep(60)
            else:
                print(f"GOES {d} {res}: not available after 5 tries; figure without it")


def classes(ax):
    for lev, c in zip((1e-7, 1e-6, 1e-5, 1e-4), "BCMX"):
        ax.axhline(lev, color="0.85", lw=0.6, zorder=0)
        ax.text(1.005, lev * 1.6, c, transform=ax.get_yaxis_transform(), fontsize=8, va="center")


def plot(obsid: str, title: str, chans, goes_dir: Path, out: Path) -> None:
    t_all = np.concatenate([c[1] for c in chans])
    t0, t1 = t_all.min(), t_all.max()
    days = context_days(t0, t1)
    groups = pairs(chans)

    fig = plt.figure(figsize=(9, 10.5))
    gs = fig.add_gridspec(4, 2, height_ratios=[1.0, 0.8, 2.6, 1.0], width_ratios=[1, 0.025],
                          hspace=0.45, wspace=0.03)
    ax1, ax2 = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[1, 0])
    ax3, cax = fig.add_subplot(gs[2, 0]), fig.add_subplot(gs[2, 1])
    ax4 = fig.add_subplot(gs[3, 0], sharex=ax3)

    # 1. GOES around the scan
    g = goes_series(goes_dir, days, "avg1m")
    if g is not None:
        tt, a, b = g
        w = (tt > t0 - timedelta(hours=4)) & (tt < t1 + timedelta(hours=4))
        ax1.semilogy(tt[w], b[w], color="tab:red", lw=0.9, label="1–8 Å")
        ax1.semilogy(tt[w], a[w], color="tab:blue", lw=0.9, label="0.5–4 Å")
        ax1.axvspan(t0, t1, color="0.6", alpha=0.35, lw=0, label="MWA scan")
        ax1.set_xlim(t0 - timedelta(hours=4), t1 + timedelta(hours=4))
        classes(ax1)
        ax1.legend(loc="upper left", fontsize=7, ncol=3, frameon=False)
    else:
        ax1.text(0.5, 0.5, "GOES not available", transform=ax1.transAxes, ha="center")
    ax1.set_ylabel("W m⁻²")
    ax1.set_title("GOES-15 X-rays, ±4 h around the MWA scan (1-min averages)", fontsize=9, loc="left")
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))

    # 2. GOES during the scan
    g2 = goes_series(goes_dir, [t0.strftime("%Y%m%d")], "irrad")
    if g2 is not None:
        tt, a, b = g2
        w = (tt >= t0) & (tt <= t1)
        ax2.semilogy(tt[w], b[w], color="tab:red", lw=0.9)
        ax2.semilogy(tt[w], a[w], color="tab:blue", lw=0.9)
        classes(ax2)
    ax2.set_xlim(t0, t1)
    ax2.set_ylabel("W m⁻²")
    ax2.set_title("GOES-15 during the scan (2 s)", fontsize=9, loc="left")
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M:%S"))

    # 3. dynamic spectrum: one equal band per pair, channels stacked inside it
    allv = np.concatenate([c[2].ravel() for c in chans])
    vmin, vmax = np.nanpercentile(allv, 1), np.nanpercentile(allv, 99.8)
    norm = LogNorm(vmin=max(vmin, 1e-3), vmax=vmax)
    tnum = mdates.date2num
    ticks, labels = [], []
    for k, grp in enumerate(groups):
        rows = np.vstack([c[2] for c in grp])
        fr = np.concatenate([c[0] for c in grp])
        tt = grp[0][1]
        edges_t = tnum(np.append(tt, tt[-1] + (tt[-1] - tt[-2])))
        edges_y = k + np.linspace(0.04, 0.96, rows.shape[0] + 1)
        m = ax3.pcolormesh(edges_t, edges_y, rows, norm=norm, cmap="inferno", shading="flat",
                           rasterized=True)
        ticks.append(k + 0.5)
        labels.append(f"{fr.min():.1f}–{fr.max():.1f}")
    ax3.set_yticks(ticks, labels, fontsize=7)
    ax3.set_ylim(0, len(groups))
    ax3.set_ylabel("MHz (each band one channel pair)")
    ax3.set_title("MWA dynamic spectrum, flux density from the shortest baselines (P-AIRCARS)",
                  fontsize=9, loc="left")
    cb = fig.colorbar(m, cax=cax)
    cb.set_label("SFU")
    plt.setp(ax3.get_xticklabels(), visible=False)

    # 4. light curves per band, over the band's median
    cols = ["tab:purple", "tab:blue", "tab:green", "tab:orange"]
    for (lo, hi), col in zip(BANDS, cols):
        sel = [c for c in chans if lo <= np.mean(c[0]) < hi]
        if not sel:
            continue
        n = min(len(c[1]) for c in sel)
        # median over every fine channel of the band, each over its own median: one channel
        # with narrowband interference (132.075 MHz on 12 Jul 2014, 11x) does not show as a burst
        rows = np.vstack([c[2][:, :n] / np.nanmedian(c[2][:, :n], axis=1, keepdims=True) for c in sel])
        lc = np.nanmedian(rows, axis=0)
        ax4.plot(sel[0][1][:n], lc / np.nanmedian(lc), color=col, lw=0.9, label=f"{lo}–{hi} MHz")
    ax4.axhline(1, color="0.7", lw=0.6)
    ax4.set_ylabel("flux / median")
    ax4.legend(fontsize=7, ncol=4, frameon=False, loc="upper left")
    ax4.set_xlim(tnum(t0), tnum(t1))
    ax4.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M:%S"))
    ax4.set_xlabel(f"UT, {t0:%d %b %Y}")
    ax4.set_title("MWA light curves (median over the channels in each band)", fontsize=9, loc="left")

    fig.suptitle(title, x=0.06, ha="left", fontsize=11)
    for ext in ("svg", "png"):
        fig.savefig(f"{out}.{ext}", dpi=130, bbox_inches="tight")
    plt.close(fig)


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("obsid")
    p.add_argument("ds", help="folder with the P-AIRCARS *_ds.npy files, or a glob pattern of them")
    p.add_argument("out", type=Path, help="output path without extension")
    p.add_argument("--goes", type=Path, default=Path("data/goes"))
    p.add_argument("--title", default=None)
    a = p.parse_args(argv)
    chans = load_ds(a.ds)
    if not chans:
        raise SystemExit(f"no *_ds.npy for {a.ds}")
    t0 = min(c[1][0] for c in chans)
    t1 = max(c[1][-1] for c in chans)
    fetch_goes(context_days(t0, t1), a.goes)
    title = a.title or f"MWA {a.obsid}, {t0:%d %B %Y}: GOES and MWA dynamic spectrum"
    a.out.parent.mkdir(parents=True, exist_ok=True)
    plot(a.obsid, title, chans, a.goes, a.out)
    print(f"{a.out}.svg  {len(chans)} channels")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
