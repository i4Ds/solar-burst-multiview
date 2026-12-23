#!/usr/bin/env python3
"""Figures for docs/dec3-2015-rerun-walkthrough.md (3 Dec 2015, Sun 1133149192, Cen A 1133139776).
Reads only figures/quiet2015/dec3_rerun/data/*.json (copied from calculon). Writes
figures/quiet2015/dec3_rerun/R1_attempts.svg and R2_cena_flags.svg."""
import json
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

plt.rcParams["svg.fonttype"] = "none"   # real text in the SVG

from solarburst.config import REPO_ROOT

FIG = REPO_ROOT / "figures/quiet2015/dec3_rerun"
DATA = FIG / "data"

WHY = {  # colour, label
    "ok":        ("#2e7d32", "images made"),
    "oom":       ("#c62828", "out of memory while cutting the Sun data into time pieces"),
    "scratch":   ("#6a1b9a", "scratch disk not reachable from the node (job died in 10 s)"),
    "noworkers": ("#ef6c00", "no worker ever started (hung 2 h, cancelled)"),
    "nojob":     ("#8d6e63", "worker job died in 1 s on node calc-c-007"),
}
FREQ = {"62-63": "80-81", "69-70": "89-90", "76-77": "98-99", "84-85": "108-109", "93-94": "119-120",
        "103-104": "132-133", "113-114": "145-146", "125-126": "160-161", "139-140": "178-179",
        "153-154": "196-197", "169-170": "216-218", "187-188": "239-241"}


def hours(s):
    t = datetime.strptime(s, "%H:%M:%S")
    return t.hour + t.minute / 60 + t.second / 3600


def attempts():
    d = json.load(open(DATA / "attempts_20261222.json"))["attempts"]
    pairs = list(FREQ)
    fig, ax = plt.subplots(figsize=(11, 5.6))
    for a in d:
        y = len(pairs) - 1 - pairs.index(a["pair"])
        x0, x1 = hours(a["start"]), hours(a["end"])
        w = max(x1 - x0, 0.06)
        ax.barh(y, w, left=x0, height=0.62, color=WHY[a["why"]][0], edgecolor="white", linewidth=1)
        if w > 0.5:
            ax.text(x0 + w / 2, y, f"{a['mem']:.1f} GB", ha="center", va="center", color="white", fontsize=8)
    ax.set_yticks(range(len(pairs)))
    ax.set_yticklabels([f"{p}  ({FREQ[p]} MHz)" for p in reversed(pairs)], fontsize=9)
    ax.set_xlabel("22 Dec 2026, time on calculon (h)")
    ax.set_xlim(10, 17)
    for t in (11 + 47 / 60, 12 + 58 / 60):
        ax.axvline(t, color="#6a1b9a", lw=0.8, ls=":")
    ax.text(11 + 47 / 60, len(pairs) - 0.4, " scratch outage", color="#6a1b9a", fontsize=8, va="bottom")
    ax.text(12 + 58 / 60, len(pairs) - 0.4, " scratch outage", color="#6a1b9a", fontsize=8, va="bottom")
    ax.grid(axis="x", color="#ddd", lw=0.6)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c, _ in WHY.values()]
    ax.legend(handles, [l for _, l in WHY.values()], loc="upper center", bbox_to_anchor=(0.5, -0.12),
              ncol=2, fontsize=8.5, frameon=False)
    ax.set_title("3 Dec 2015: every P-AIRCARS run, one row per channel pair. "
                 "Number in the bar: memory per worker.", fontsize=10.5)
    fig.tight_layout()
    fig.savefig(FIG / "R1_attempts.svg")
    plt.close(fig)


def cena_flags():
    a = json.load(open(DATA / "cenA_93-94_birli.json"))
    b = json.load(open(DATA / "cenA_93-94_after_paircars.json"))
    f = np.array(a["freq_mhz"])
    amp_a = np.array([np.nan if v is None else v for v in a["amp"]])
    amp_b = np.array([np.nan if v is None else v for v in b["amp"]])
    fl_a = np.array(a["flag_frac"]) > 0.99
    c03 = [120.935, 118.415, 119.695, 119.655, 119.055, 118.455, 120.335, 120.895]  # QA C03, pair 93-94
    fig, axs = plt.subplots(2, 1, figsize=(11, 6), sharex=True)
    for ax, amp, title in ((axs[0], amp_a, "Cen A as unpacked from the archive copy: 10 channels flagged (grey)"),
                           (axs[1], amp_b, "The same file after P-AIRCARS started: no flags left")):
        for x in f[fl_a]:
            ax.axvspan(x - 0.02, x + 0.02, color="#bbb" if ax is axs[0] else "#f3d0d0", lw=0)
        ax.plot(f, amp, "o-", color="#1f4e79", ms=3.5, lw=1)
        ax.set_ylabel("median Stokes I\n(uncalibrated units)")
        ax.set_title(title, fontsize=10, loc="left")
        ax.set_ylim(400, 800)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    for x in c03:
        y = amp_b[np.argmin(abs(f - x))]
        axs[1].annotate("", xy=(x, y - 12), xytext=(x, y - 70),
                        arrowprops=dict(arrowstyle="->", color="#c62828", lw=1))
    axs[1].text(118.42, 785, "red arrows: channels the quality check calls interference (C03, 50 σ); "
                "pink: the channels that were flagged before", color="#c62828", fontsize=8.5, va="top")
    for x, lab in ((119.055, "centre 93"), (120.335, "centre 94"), (119.675, "edge 93 | 94")):
        axs[0].text(x, 410, lab, ha="center", fontsize=8, color="#555")
    axs[1].set_xlabel("frequency (MHz), coarse channels 93 and 94, 40 kHz fine channels")
    fig.tight_layout()
    fig.savefig(FIG / "R2_cena_flags.svg")
    plt.close(fig)


if __name__ == "__main__":
    attempts()
    cena_flags()
    print("wrote", FIG)
