"""Timeline of the prototype runs: what ran when, and how many P-AIRCARS runs at once.

    python make_figures.py      # reads results/timeline_*.jsonl, writes results/prototype_timelines.svg
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

plt.rcParams["svg.fonttype"] = "none"      # real text in the SVG
RES = Path(__file__).resolve().parent / "results"
FW = [("airflow", "Airflow 3.4.1 (pool, shared by both DAGs)"),
      ("prefect", "Prefect 3.9.9 (server-side limit, shared)"),
      ("snakemake", "Snakemake 9.27.2 (--resources, one per process)")]
COL = {"locate": "#9e9e9e", "extract": "#9e9e9e", "derive": "#9e9e9e", "pc_run": "#1f77b4",
       "qa": "#2ca02c", "figs": "#ff7f0e", "activity": "#ff7f0e", "cleanup": "#ff7f0e"}


def load(fw):
    return [json.loads(x) for x in (RES / f"timeline_{fw}.jsonl").read_text().splitlines()]


fig, axes = plt.subplots(2, 3, figsize=(15, 7.5), gridspec_kw={"height_ratios": [3, 1.3]})
for j, (fw, title) in enumerate(FW):
    recs = load(fw)
    t0 = min(r["start"] for r in recs)
    rows = []
    for day in ("Q1", "A1"):
        rows += sorted({(day, r["stage"], r["key"]) for r in recs if r["day"] == day},
                       key=lambda x: min(r["start"] for r in recs if (r["day"], r["stage"], r["key"]) == x))
    ax = axes[0, j]
    for i, row in enumerate(rows):
        for r in recs:
            if (r["day"], r["stage"], r["key"]) != row:
                continue
            fail = r["outcome"] == "fail"
            ax.barh(i, r["end"] - r["start"], left=r["start"] - t0, height=0.7, color=COL[r["stage"]],
                    hatch="///" if fail else None, edgecolor="#d62728" if fail else "none", lw=1.2)
    ax.set_yticks(range(len(rows)), [f"{d} {s}{' ' + k if k else ''}" for d, s, k in rows], fontsize=7)
    ax.invert_yaxis()
    ax.set_title(title, fontsize=10)
    ax.set_xlabel("seconds since start")
    # P-AIRCARS runs at once
    pc = [r for r in recs if r["stage"] == "pc_run"]
    ev = sorted([(r["start"] - t0, 1) for r in pc] + [(r["end"] - t0, -1) for r in pc])
    xs, ys, n = [0], [0], 0
    for t, d in ev:
        xs += [t, t]
        ys += [n, n + d]
        n += d
    b = axes[1, j]
    b.plot(xs, ys, color="#1f77b4")
    b.axhline(2, color="#d62728", ls="--", lw=1)
    b.text(0.02, 2.15, "limit 2 per snakemake process" if fw == "snakemake" else "limit 2, shared by both days", color="#d62728", fontsize=8,
           transform=b.get_yaxis_transform())
    b.set_ylim(0, 4.8)
    b.set_ylabel("P-AIRCARS runs at once", fontsize=8)
    b.set_xlabel("seconds since start")
    b.set_xlim(axes[0, j].get_xlim())
    b.text(0.98, 0.85, f"peak {max(ys)}", ha="right", transform=b.transAxes, fontsize=9,
           color="#d62728" if max(ys) > 2 else "black")
fig.suptitle("One stub day of the quiet-Sun pipeline (Q1) and one of the active-Sun pipeline (A1), run at once. "
             "Blue: P-AIRCARS run per pair (stub, 2 s); hatched red: failed try. "
             f"Made {time.strftime('%d %b %Y')}.", fontsize=10)
fig.tight_layout()
fig.savefig(RES / "prototype_timelines.svg")
fig.savefig(RES / "prototype_timelines.png", dpi=110)
print(RES / "prototype_timelines.svg")


# ------------------------------------------------------------------ restart test
# Each framework ran day K1 with 6 s stub runs and was killed while the pair runs
# were going (Snakemake: head process; Prefect: flow process; Airflow: all of
# `airflow standalone`), then started again. Bars: how often each stage ran to its end.
NOTE = {"airflow": "kept all finished stages; the killed try used up pc_run 069-070's\n"
                   "only retry, so the fix-library retry (F2) was refused: pair failed",
        "prefect": "locate, extract, derive ran again (no result cache);\n"
                   "the killed flow run stays 'Running' on the server",
        "snakemake": "kept locate, extract, derive; the pair runs going at the\n"
                     "kill ran again, also 057-058, which had just finished"}
order = ["locate", "extract", "derive", "pc_run 057-058", "pc_run 069-070", "pc_run 081-082", "pc_run 093-094",
         "qa 057-058", "qa 069-070", "qa 081-082", "figs", "activity", "cleanup"]
fig, axes = plt.subplots(1, 3, figsize=(15, 4.8), sharey=True)
for ax, (fw, title) in zip(axes, FW):
    recs = [json.loads(x) for x in (RES / f"restart_{fw}.jsonl").read_text().splitlines()]
    ok = {s: 0 for s in order}
    bad = {s: 0 for s in order}
    for r in recs:
        k = f"{r['stage']} {r['key']}".strip()
        (bad if r["outcome"] == "fail" else ok)[k] += 1
    y = range(len(order))
    ax.barh(y, [ok[s] for s in order], color="#1f77b4", label="ran to the end, ok")
    ax.barh(y, [bad[s] for s in order], left=[ok[s] for s in order], color="#d62728", hatch="///",
            label="ran to the end, failed")
    ax.set_yticks(y, order, fontsize=8)
    ax.invert_yaxis()
    ax.axvline(1, color="k", lw=0.6, ls=":")
    ax.set_xlim(0, 3)
    ax.set_xlabel("times the stage ran (killed tries not counted)")
    ax.set_title(title.split(" (")[0], fontsize=10)
    ax.text(0.98, 0.02, NOTE[fw], ha="right", va="bottom", fontsize=8, transform=ax.transAxes,
            bbox=dict(fc="white", ec="#999"))
axes[0].legend(fontsize=8, loc="upper right")
fig.suptitle("Restart test: the framework is killed during the pair runs and started again "
             f"(like the 23:59 wall-time end on calculon). Made {time.strftime('%d %b %Y')}.", fontsize=10)
fig.tight_layout()
fig.savefig(RES / "prototype_restart.svg")
fig.savefig(RES / "prototype_restart.png", dpi=110)
print(RES / "prototype_restart.svg")
