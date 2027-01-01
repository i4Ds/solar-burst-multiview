"""Verdict of the quality check per band on the eight quiet-Sun days, before and after the leakage
table test S06 and the rerun of 1 Jan 2027.

    python leakage_qa_figs.py <folder with final/ and before/ of qa_refresh_20270101> <out folder>
"""
import json, sys, time
from pathlib import Path
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch
plt.rcParams["svg.fonttype"] = "none"
src, out = Path(sys.argv[1]), Path(sys.argv[2])
DAY = {"1089174016": "12 Jul 2014", "1093148224": "27 Aug 2014", "1094959208": "17 Sep 2014", "1097380880": "15 Oct 2014",
       "1111376776": "26 Mar 2015", "1132976944": "1 Dec 2015", "1133149192": "3 Dec 2015", "1133581016": "8 Dec 2015"}
C = ["#8cc08c", "#f0c96a", "#b00020"]
fig, ax = plt.subplots(1, 2, figsize=(16, 6), layout="constrained", sharey=True)
n = [[0, 0, 0], [0, 0, 0]]
for i, o in enumerate(DAY):
    b = json.load(open(src / "before" / o / "metrics.json"))["qa"]; a = json.load(open(src / "final" / o / "summary.json"))
    for j, p in enumerate(sorted(a, key=lambda p: int(p.split("-")[0]))):
        marks = a[p]["marks"]; k = [1 if b[p]["verdict"] == "poor" else 0, 2 if marks else 1 if a[p]["verdict"] == "poor" else 0]
        for s in (0, 1):
            n[s][k[s]] += 1; ax[s].add_patch(plt.Rectangle((j - .5, i - .5), 1, 1, fc=C[k[s]], ec="w", lw=2))
        for m, (c, w) in enumerate(sorted(marks.items())):
            t = f"{int(c)*1.28:.0f}: " + "+".join("I" if x == "brightness" else "V" for x in w)
            ax[1].text(j, i + (0 if len(marks) == 1 else -.2 + .4 * m), t, ha="center", va="center", color="w", fontsize=8.5)
pairs = sorted(a, key=lambda p: int(p.split("-")[0]))
for s, t in enumerate(("before (checks of 20 to 29 December)", "now, with the leakage table test (rerun 1 January)")):
    ax[s].set_xlim(-.5, 11.5); ax[s].set_ylim(7.5, -.5); ax[s].set_yticks(range(8), DAY.values()); ax[s].set_xlabel("channel pair (MHz)")
    ax[s].set_xticks(range(12), ["/".join(f"{int(c)*1.28:.0f}" for c in p.split("-")) for p in pairs], rotation=45)
    ax[s].set_title(f"{t}: {n[s][0]} of 96 pass")
    ax[s].tick_params(length=0); [v.set_visible(False) for v in ax[s].spines.values()]
fig.legend([Patch(fc=c) for c in C], ["passes", "another test fails", "leakage table suspicious: instrumental (MHz: I = brightness, V = circular polarisation not reliable)"],
           loc="outside lower center", ncol=3, frameon=False)
fig.suptitle(f"Quality check of the eight quiet-Sun days, per channel pair (made {time.strftime('%Y-%m-%d %H:%M')})")
out.mkdir(parents=True, exist_ok=True)
for e in ("svg", "png"): fig.savefig(out / f"qa_eight_days.{e}", dpi=130)
print(n)
