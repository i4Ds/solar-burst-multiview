#!/usr/bin/env python3
"""Figure of one day's bursts (bursts pipeline, 30 Dec 2026).

    python scripts/bursts_figure.py <day dir with bursts/> [--out figures/active/<name>]

Top: MWA dynamic spectrum made from the maps (brightest point on the Sun, T_B, per
channel and time step, log scale). Bursts marked by their start-end interval.
Bottom: light curves of the channels with bursts, background (running median) dashed.
Reads <day>/bursts/lightcurves.npz and bursts.csv (qs/bursts.py).
"""
from __future__ import annotations

import argparse
import ast
import csv
import datetime as dt
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import sys  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent / "calculon"))
from qs.bursts import parse_t  # noqa: E402
from matplotlib.colors import LogNorm  # noqa: E402

plt.rcParams["svg.fonttype"] = "none"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("day", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--title", default="")
    a = ap.parse_args()
    z = np.load(a.day / "bursts" / "lightcurves.npz", allow_pickle=False)
    meta = ast.literal_eval(str(z["meta"][0]))
    rows = [r for r in csv.DictReader(open(a.day / "bursts" / "bursts.csv")) if r["status"] == "ok"]
    mhz = sorted(meta, key=float)
    t0 = min(parse_t(meta[m]["t0"]) for m in mhz)
    step = min(meta[m]["step"] for m in mhz)
    n = max(int(round((parse_t(meta[m]["t0"]) - t0).total_seconds() / step)) + len(z[f"{m}_t"])
            for m in mhz)
    ds = np.full((len(mhz), n), np.nan)
    for i, m in enumerate(mhz):
        off = (parse_t(meta[m]["t0"]) - t0).total_seconds()
        j = np.round((z[f"{m}_t"] + off) / step).astype(int)
        ds[i, j[j < n]] = z[f"{m}_tb"][j < n]
    tsec = np.arange(n) * step

    def sec(s):
        return (parse_t(s) - t0).total_seconds()

    with_b = sorted({r["freq_mhz"] for r in rows}, key=float)
    fig = plt.figure(figsize=(14, 9))
    ax = fig.add_axes([0.07, 0.47, 0.78, 0.45])
    cax = fig.add_axes([0.86, 0.47, 0.012, 0.45])
    good = ds[np.isfinite(ds) & (ds > 0)]
    im = ax.pcolormesh(tsec, np.arange(len(mhz)), ds, shading="nearest", cmap="jet",
                       norm=LogNorm(vmin=max(np.percentile(good, 1), 0.05), vmax=np.percentile(good, 99.9)))
    fig.colorbar(im, cax=cax, label="brightest point T_B (MK)")
    ax.set_yticks(np.arange(len(mhz)))
    ax.set_yticklabels([f"{float(m):.1f}" for m in mhz], fontsize=6)
    ax.set_ylabel("MHz")
    for r in rows:
        i = mhz.index(f"{float(r['freq_mhz']):.2f}")
        col = {"solar": "white", "instrumental": "magenta"}.get(r["origin"], "grey")
        ax.plot([sec(r["t_start"]), sec(r["t_end"]) + step], [i, i], color=col, lw=3, solid_capstyle="butt")
    ax.set_xlim(tsec[0], tsec[-1])
    ax.set_title(f"{a.title}  MWA dynamic spectrum from the maps, {step:g} s; "
                 f"bars: bursts (white solar, grey one channel only, magenta instrumental)", fontsize=10)
    ax2 = fig.add_axes([0.07, 0.07, 0.78, 0.32], sharex=ax)
    cols = plt.cm.viridis(np.linspace(0, 0.9, max(len(with_b), 1)))
    for c, m in zip(cols, with_b[:12]):
        off = (parse_t(meta[m]["t0"]) - t0).total_seconds()
        ax2.plot(z[f"{m}_t"] + off, z[f"{m}_tb"], color=c, lw=0.8, label=f"{float(m):.2f} MHz")
        ax2.plot(z[f"{m}_t"] + off, z[f"{m}_bg"], color=c, lw=0.8, ls="--")
    ax2.set_yscale("log")
    ax2.set_xlabel(f"seconds after {t0:%Y-%m-%d %H:%M:%S} UTC")
    ax2.set_ylabel("T_B (MK)")
    ax2.legend(fontsize=6, ncol=4, loc="upper right")
    ax2.set_title(f"{len(rows)} bursts in {len(with_b)} of {len(mhz)} channels, "
                  f"{len({r['event_id'] for r in rows})} events; dashed: background (running median)", fontsize=10)
    fig.text(0.99, 0.005, f"made {dt.date.today():%d %b %Y}, qs/bursts.py", ha="right", fontsize=7)
    out = a.out or a.day / "bursts" / "bursts_dynspec"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out.with_suffix(".png"), dpi=130)
    fig.savefig(out.with_suffix(".svg"))
    print(out.with_suffix(".png"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
