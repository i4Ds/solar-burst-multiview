#!/usr/bin/env python3
"""17 Sep 2014 deep dive: D-table amplitude and phase coherence per polarisation round (from dtable.json)."""
import json
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt

plt.rcParams["svg.fonttype"] = "none"
D = Path(__file__).resolve().parents[2] / "figures/quiet2014/sep17_wt"
j = json.load(open(D / "dtable.json"))
COL = {139: "tab:blue", 140: "tab:red"}; MHZ = {139: "177.91", 140: "179.20"}
fig, ax = plt.subplots(1, 2, figsize=(12, 4), constrained_layout=True)
for c in (139, 140):
    rs = sorted(int(k.split("_r")[1]) for k in j if k.startswith(f"{c}_"))
    for corr, ls in (("xx", "-"), ("yy", "--")):
        amp = [np.nanmedian(j[f"{c}_r{r}"][corr]["med_amp"]) for r in rs]
        coh = [np.nanmedian(j[f"{c}_r{r}"][corr]["coherence"]) for r in rs]
        ax[0].plot(rs, amp, "o" + ls, color=COL[c], label=f"{MHZ[c]} MHz {corr.upper()}")
        ax[1].plot(rs, coh, "o" + ls, color=COL[c], label=f"{MHZ[c]} MHz {corr.upper()}")
ax[0].axhline(1, color="k", lw=0.6); ax[1].axhline(1, color="k", lw=0.6)
ax[0].set_title("D table: median gain amplitude over tiles"); ax[0].set_ylabel("|g|")
ax[1].set_title("D table: phase coherence over tiles\n|Σ g| / Σ |g| (1 = same phase on every tile)")
for a in ax:
    a.set_xlabel("polarisation self-cal round (pipeline run)"); a.legend(fontsize=7)
fig.suptitle("17 Sep 2014, reference run: the stored D tables")
for e in ("svg", "png"):
    fig.savefig(D / f"dtable_rounds.{e}", dpi=130)
