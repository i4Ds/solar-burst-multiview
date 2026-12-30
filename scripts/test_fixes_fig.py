"""Test outcomes before and after the storm-day test fixes (installed 31 Dec 2026, 1822160),
on four days: share of frames (or pairs) that pass, warn, are not measurable, or fail.
Input: figures/quiet2024/storm_days/test_fixes_counts.json (qs-cmp/fix31/dump.py on calculon).
python scripts/test_fixes_fig.py"""
import json, datetime
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams.update({"svg.fonttype": "none", "font.size": 9})
D = Path(__file__).resolve().parents[1] / "figures/quiet2024/storm_days"
c = json.load(open(D / "test_fixes_counts.json"))
days = [("1133581016", "8 Dec 2015 (quiet)"), ("1111376776", "26 Mar 2015 (storm, bursts)"),
        ("1418529616", "18 Dec 2024 (storm)"), ("1416628816", "26 Nov 2024 (strong storm)")]
tests = ["I01", "I02", "I05", "I06", "I07", "I08", "I13"]
st = [("pass", "#4a9a4a"), ("warn", "#e8a33d"), ("info", "#9a9a9a"), ("fail", "#c8423b"), ("error", "#6b2a8a")]
lab = {"pass": "pass", "warn": "warning", "info": "not measurable", "fail": "fail", "error": "error"}
fig, axs = plt.subplots(len(days), 1, figsize=(9, 9.5), sharex=True)
for ax, (o, name) in zip(axs, days):
    for i, t in enumerate(tests):
        for k, when in enumerate(("old", "new")):
            v = c.get(f"{o}|{t}|{when}", {})
            n = sum(v.get(s, 0) for s, _ in st)
            x = i + (k - 0.5) * 0.38
            if not n:
                ax.text(x, 0.5, "–", ha="center", va="center", color="#777")
                continue
            b = 0.0
            for s, col in st:
                f = v.get(s, 0) / n
                if f:
                    ax.bar(x, f, 0.34, bottom=b, color=col, edgecolor="white", lw=0.4)
                b += f
            ax.text(x, -0.03, "before" if when == "old" else "after", ha="center", va="top", fontsize=6.5, color="#444")
    ax.set_ylim(0, 1)
    ax.set_ylabel("share of frames")
    ax.set_title(name, loc="left", fontsize=9.5)
    ax.spines[["top", "right"]].set_visible(False)
axs[-1].set_xticks(range(len(tests)))
axs[-1].set_xticklabels(["I01 quiet-Sun T_B", "I02 disk flux", "I05 pair ratio", "I06 pair picture",
                         "I07 centroid", "I08 image time", "I13 10 s frames"], fontsize=8)
axs[-1].tick_params(axis="x", pad=12)
h = [plt.Rectangle((0, 0), 1, 1, color=col) for _, col in st[:4]]
fig.legend(h, [lab[s] for s, _ in st[:4]], loc="upper left", bbox_to_anchor=(0.01, 0.965), ncol=4, frameon=False)
fig.suptitle("Test results before (tests 0a758a4) and after the storm-day fixes (1822160)", x=0.01, ha="left", fontsize=11)
fig.text(0.01, 0.005, f"Made {datetime.date.today():%d %b %Y}. Before: earlier test runs of the same P-AIRCARS products; "
         "I13 is new. – : test skipped (no pairs, 2024 data are single channels).", fontsize=7, color="#555")
fig.tight_layout(rect=(0, 0.02, 1, 0.94))
for ext in ("svg", "png"):
    fig.savefig(D / f"test_fixes_31dec.{ext}", dpi=130)
print("written", D / "test_fixes_31dec.svg")
