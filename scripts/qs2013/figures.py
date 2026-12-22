"""Figures for docs/qs-2013-calibrators.md.
    python scripts/qs2013/figures.py CAT_PERCHANNEL.csv BPASS_PAIRS.csv OUTDIR
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import BoundaryNorm, ListedColormap

plt.rcParams.update({"svg.fonttype": "none", "font.size": 9, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.edgecolor": "#666666",
                     "axes.labelcolor": "#191919", "xtick.color": "#666666", "ytick.color": "#666666"})
BLUE = ["#0e3d7e", "#2370cd", "#519ced", "#9dc8f7", "#e3eefb"]   # near -> far
BINS = [0, 0.25, 1, 7, 30, 1e4]
LAB = ["< 6 h", "6-24 h", "1-7 days", "7-30 days", "> 30 days"]


def coverage(perch, out):
    p = pd.read_csv(perch)
    p["adt"] = p.dt_days.abs()
    days = list(dict.fromkeys(p.date))
    fig, axs = plt.subplots(1, 2, figsize=(10, 7.5), gridspec_kw=dict(width_ratios=[31, 11]), sharey=False)
    cmap = ListedColormap(BLUE); norm = BoundaryNorm(BINS, cmap.N)
    for ax, (setname, g) in zip(axs, p.groupby(p.obs_id >= 1067500000)):
        chs = sorted(g.ch.unique()); ds = list(dict.fromkeys(g.date))
        M = g.pivot(index="ch", columns="date", values="adt").loc[chs, ds].values
        ax.pcolormesh(np.arange(len(ds) + 1), np.arange(len(chs) + 1), M, cmap=cmap, norm=norm,
                      edgecolors="white", linewidth=1)
        ax.set_yticks(np.arange(len(chs)) + 0.5, [f"{c} ({c * 1.28:.0f} MHz)" for c in chs])
        ax.set_xticks(np.arange(len(ds)) + 0.5, [d[5:] for d in ds], rotation=90)
        ax.set_title(("Set B (Nov 2013)" if setname
                      else "Set A (Aug-Nov 2013 drift scans)"), fontsize=9, loc="left")
        ax.tick_params(length=0); [s.set_visible(False) for s in ax.spines.values()]
    h = [plt.Rectangle((0, 0), 1, 1, color=c) for c in BLUE]
    fig.legend(h, LAB, loc="lower center", ncol=5, frameon=False,
               title="Time to the nearest archived calibrator scan that has this channel")
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(out / "coverage_map.svg")
    fig.savefig(out / "coverage_map_preview.png", dpi=80) if "PREVIEW" in __import__("os").environ else None
    plt.close(fig)


def stability(pairs, out):
    d = pd.read_csv(pairs)
    g = d.groupby(["cal_a", "cal_b", "name_a", "name_b"]).agg(
        dt=("dt_days", "first"), amp=("amp_rms_pct", "median"), ph=("ph_rms_deg", "median")).reset_index()
    sun = g.name_a.eq("3C444") | g.name_b.eq("3C444")
    cena = g.name_a.eq("CenA") & g.name_b.eq("CenA")
    kinds = [("Cen A vs Cen A", cena & ~sun, "#257de0", "o"),
             ("different sources", ~cena & ~sun, "#f47230", "s"),
             ("one side 3C444 (Sun in its data)", sun, "#9c9c9c", "^")]
    fig, axs = plt.subplots(1, 2, figsize=(10, 3.8))
    for ax, col, ylab in ((axs[0], "ph", "tile phase scatter (deg)"), (axs[1], "amp", "tile amplitude scatter (%)")):
        for lab, m, c, mk in kinds:
            ax.scatter(g.dt[m].abs(), g[col][m], s=36, color=c, marker=mk, label=lab,
                       edgecolor="white", linewidth=1, zorder=3)
        ax.set_xscale("log"); ax.set_xlabel("time between the two calibrator scans (days)")
        ax.set_ylabel(ylab); ax.grid(True, color="#e6e6e6", linewidth=0.6, zorder=0)
        ax.set_ylim(0, 145 if col == "ph" else None)
    axs[0].axhline(133, color="#666666", linewidth=1, linestyle=":")
    axs[0].text(0.3, 136, "random phases (133 deg)", color="#666666", fontsize=8)
    h, l = axs[0].get_legend_handles_labels()
    fig.legend(h, l, frameon=False, fontsize=8, loc="lower center", ncol=3)
    fig.tight_layout(rect=(0, 0.08, 1, 1)); fig.savefig(out / "bandpass_stability.svg")
    fig.savefig(out / "bandpass_stability_preview.png", dpi=80) if "PREVIEW" in __import__("os").environ else None
    plt.close(fig)


if __name__ == "__main__":
    out = Path(sys.argv[3]); out.mkdir(parents=True, exist_ok=True)
    coverage(sys.argv[1], out); stability(sys.argv[2], out)
