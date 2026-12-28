import sys, csv, json, glob, os
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from rule import xp_outliers, _wrap
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
base = sys.argv[1]; out = sys.argv[2]
days = sorted(glob.glob(f"{base}/*/xfit.tsv"))
res = {}
fig, axs = plt.subplots(len(days), 1, figsize=(11, 2.3 * len(days)), sharex=True)
for ax, t in zip(axs, days):
    obs = t.split("/")[-2]
    rows = [(r["pair"], int(r["ch"]), float(r["mhz"]) * 1e6, float(r["phase_deg"]) if r["phase_deg"] != "nan" else np.nan, float(r["fit_deg"]))
            for r in csv.DictReader(open(t), delimiter="\t")]
    o, med, day = xp_outliers([r[:4] for r in rows])
    res[obs] = {"day_median": round(day, 1), "outliers": o}
    f = np.array([r[2] for r in rows]) / 1e6; ph = np.array([r[3] for r in rows]); fit = np.array([r[4] for r in rows])
    isbad = np.array([r[0] in o for r in rows])
    ax.plot(f[~isbad], ph[~isbad], ".", color="k", ms=3, label="Measured on the calibrator (pass 1)")
    ax.plot(f[isbad], ph[isbad], ".", color="red", ms=4, label="Measured, pair rejected (> 20° from day median)")
    ax.plot(f, fit, "-", color="tab:blue", lw=1, label="Fit used so far (all pairs)")
    for p, v in o.items():
        fp = f[[r[0] == p for r in rows]]
        ax.plot([fp.min(), fp.max()], [v["set_deg"]] * 2, "-", color="green", lw=3, label="New: median of 4 nearest good pairs" if p == list(o)[0] else None)
    ax.axhline(day, color="gray", ls=":", lw=0.8)
    ax.set_ylim(-180, 180); ax.set_yticks([-180, -90, 0, 90, 180]); ax.grid(alpha=.3)
    ax.set_ylabel("Phase (°)")
    ax.set_title(f"{obs}: day median {day:.1f}°, rejected pairs: {', '.join(o) or 'none'}", fontsize=9, loc="left")
axs[0].legend(fontsize=7, ncol=2, loc="lower left")
axs[-1].set_xlabel("Frequency (MHz)")
fig.suptitle("Calibrator cross-hand phase per fine channel, every day with a fit", y=0.995)
fig.tight_layout(); fig.savefig(out, dpi=110); fig.savefig(out.replace(".png", ".svg"))
print(json.dumps(res, indent=1))
