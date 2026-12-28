import json, csv, numpy as np
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
b = json.load(open("xsun_before_swap.json")); a = json.load(open("xsun_after_swap.json"))
rows = list(csv.DictReader(open("../xfitall/1132976944/xfit.tsv"), delimiter="\t"))
f = np.array([float(r["mhz"]) for r in rows]); ph = np.array([float(r["phase_deg"]) for r in rows]); fit = np.array([float(r["fit_deg"]) for r in rows])
def ch(j):
    out = []
    for pair, p in j["pairs"].items():
        for mhz, c in p["channels"].items():
            out.append((float(mhz), c["psi_deg"], 100 * c["pol"], pair))
    return sorted(out)
cb, ca = ch(b), ch(a)
fig, ax = plt.subplots(3, 1, figsize=(11, 11), sharex=True, gridspec_kw=dict(height_ratios=[1.2, 1, 0.7]))
ax[0].plot(f, ph, ".", color="k", ms=4, label="Cen A phase per fine channel (first run)")
ax[0].plot(f, fit, "-", color="tab:blue", lw=1.2, label="Fitted over the band (second run, used so far)")
for pair, p in b["pairs"].items():
    if p.get("new_phase_deg") is not None:
        fp = f[[r["pair"] == pair for r in rows]]
        ax[0].plot([fp.min(), fp.max()], [p["new_phase_deg"]] * 2, color="tab:orange", lw=4, solid_capstyle="butt",
                   label="New step: fit + angle measured on the Sun" if pair == "139-140" else None)
        ax[0].annotate(f"{p['new_phase_deg']:+.1f}°", (fp.mean(), p["new_phase_deg"]), xytext=(0, -16), textcoords="offset points", ha="center", color="tab:orange", fontsize=9)
for k, pair in enumerate(("153-154", "169-170", "187-188")):
    fp = f[[r["pair"] == pair for r in rows]]
    ax[0].plot([fp.min(), fp.max()], [-11.3] * 2, color="green", lw=2.5, solid_capstyle="butt",
               label="Rerun by hand, now official (−11.3°)" if k == 0 else None)
ax[0].set_ylabel("Cross-hand phase (°)"); ax[0].set_ylim(-60, 180); ax[0].grid(alpha=.3); ax[0].legend(fontsize=8, loc="upper left")
ax[0].set_title("1 Dec 2015: cross-hand phase per channel", loc="left", fontsize=10)
ok = lambda c: c[2] >= 2
for c, col, lab in ((cb, "red", "Second run (before)"), (ca, "green", "Official run now")):
    x = np.array([q[0] for q in c]); y = np.array([q[1] for q in c]); m = np.array([ok(q) for q in c])
    ax[1].plot(x[m], y[m], "o", color=col, ms=7, label=f"{lab}, polarisation ≥ 2 %")
    ax[1].plot(x[~m], y[~m], "o", mfc="none", color=col, ms=6, label=f"{lab}, polarisation < 2 % (not used)")
ax[1].axhspan(-10, 10, color="0.85", zorder=0, label="Accepted (±10°)")
ax[1].axhline(0, color="k", lw=0.6)
ax[1].set_ylabel("Angle between U and V\non the Sun (°)"); ax[1].set_ylim(-90, 90); ax[1].set_yticks([-90, -45, -10, 0, 10, 45, 90]); ax[1].grid(alpha=.3)
ax[1].legend(fontsize=8, ncol=2, loc="lower left"); ax[1].set_title("Angle measured on the Sun (where I > half its peak, scan mean)", loc="left", fontsize=10)
for c, col in ((cb, "red"), (ca, "green")):
    ax[2].plot([q[0] for q in c], [q[2] for q in c], "o-", color=col, ms=5, lw=0.8)
ax[2].axhline(2, color="k", ls="--", lw=0.8); ax[2].text(80, 2.2, "2 %: below, the Sun cannot tell", fontsize=8)
ax[2].set_ylabel("|V + iU| / I (%)"); ax[2].set_xlabel("Frequency (MHz)"); ax[2].grid(alpha=.3)
ax[2].set_title("Polarisation on the Sun (noise storm from 178 MHz up)", loc="left", fontsize=10)
fig.tight_layout(); fig.savefig("xsun_dec1.png", dpi=120); fig.savefig("xsun_dec1.svg")
