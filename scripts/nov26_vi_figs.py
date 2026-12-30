"""Figures for the 26 Nov 2024 |V/I| > 1 deep dive (docs/deepdive-storm-days.md).
Inputs (made on calculon by qs-cmp/nov26vi/vi.py and the activity files):
  peak_vi_alldays.json, vi.json, maps_040105.npz, qa/<ch>/qa.json in DIR.
python scripts/nov26_vi_figs.py DIR"""
import json, sys, datetime, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams.update({"svg.fonttype": "none", "font.size": 10})
D = sys.argv[1]; OUT = "figures/quiet2024/nov26_vi/"
MADE = "made " + datetime.date.today().isoformat()

# 1: |V/I| at the brightest point, every day
a = json.load(open(f"{D}/peak_vi_alldays.json"))
fig, ax = plt.subplots(figsize=(8, 4.5))
for o, r in a.items():
    if not r["ch"]: continue
    f = sorted(r["ch"], key=float); v = [r["ch"][k] for k in f]
    new = r["date"] >= "2024"
    ax.plot([float(x) for x in f], v, "o-", ms=3, lw=1, color="tab:red" if new else "tab:blue", alpha=.8,
            label=None)
ax.plot([], [], "o-", color="tab:blue", label="2014-2015 days (8)")
ax.plot([], [], "o-", color="tab:red", label="2024-2026 days (11)")
ax.axhline(1, color="k", ls="--", lw=1); ax.text(72, 1.15, "|V/I| = 1: above this is impossible", fontsize=9)
ax.set_yscale("log"); ax.set_ylim(1e-3, 2e3); ax.set_xlabel("Frequency (MHz)")
ax.set_ylabel("|V/I| at the brightest point\n(median over the 10 s frames)")
ax.set_title("Polarisation at the brightest point, all quiet-Sun days")
ax.legend(loc="upper left"); ax.text(1, -0.14, MADE, transform=ax.transAxes, ha="right", fontsize=8)
fig.tight_layout(); fig.savefig(OUT + "01_peak_vi_alldays.svg"); fig.savefig(OUT + "01_peak_vi_alldays.png", dpi=110)

# 2: maps at 04:01:05.5
m = np.load(f"{D}/maps_040105.npz")
fs = ["153.52", "181.68", "202.16", "239.28"]
fig, axs = plt.subplots(2, 4, figsize=(13, 6.6))
for j, f in enumerate(fs):
    I, V = m[f]; dx = float(m[f + "_dx"]); n = I.shape[0]; e = n / 2 * dx / 960
    k = np.unravel_index(np.nanargmax(I), I.shape)
    for i, (arr, nm) in enumerate(((I, "I"), (V, "V"))):
        ax = axs[i, j]; lim = np.nanmax(np.abs(I))
        im = ax.imshow(arr / lim, origin="lower", cmap="jet" if nm == "I" else "RdBu_r",
                       vmin=0 if nm == "I" else -1, vmax=1, extent=[-e, e, -e, e])
        ax.add_patch(plt.Circle((0, 0), 1, fill=False, color="w" if nm == "I" else "k", lw=.8))
        ax.set_title(f"{float(f):.2f} MHz  Stokes {nm}" + (f"\nV/I at the brightest point {V[k]/I[k]:+.2f}" if nm == "V" else ""), fontsize=9)
        ax.set_xticks([-2, 0, 2]); ax.set_yticks([-2, 0, 2])
        if j == 0: ax.set_ylabel("R$_\\odot$")
        plt.colorbar(im, ax=ax, fraction=.046, label=f"{nm} / peak of I")
fig.suptitle("26 Nov 2024 (1416628816), 10 s frame 04:01:05.5, P-AIRCARS. Circle: optical disk", fontsize=11)
fig.text(.99, .01, MADE, ha="right", fontsize=8)
fig.tight_layout(); fig.savefig(OUT + "02_maps_IV.svg"); fig.savefig(OUT + "02_maps_IV.png", dpi=100)

# 3: what the test measured, per channel
v = json.load(open(f"{D}/vi.json"))
f = sorted(v, key=float); x = [float(k) for k in f]
g = lambda k, key: np.median([r[key] for r in v[k] if r[key] is not None])
det = [g(k, "I_med") / g(k, "I_off_rms") for k in f]
neg = [100 * g(k, "ifrac_neg") for k in f]
dmed = [g(k, "vi_med") for k in f]
pk = [a["1416628816"]["ch"].get(float(k), a["1416628816"]["ch"].get(k, np.nan)) for k in f]
fig, (a1, a2) = plt.subplots(2, 1, figsize=(8, 6.5), sharex=True)
a1.semilogy(x, det, "o-", color="tab:green", label="disk median of I / off-disk noise")
a1.axhline(1, color="k", ls="--", lw=1); a1.set_ylabel("disk level / noise")
a1b = a1.twinx(); a1b.plot(x, neg, "s:", color="tab:gray", ms=3); a1b.set_ylabel("disk pixels with I < 0 (%)", color="tab:gray")
a1.set_title("26 Nov 2024: the quiet disk is below the noise in every channel")
a1.legend(loc="lower left")
a2.semilogy(x, dmed, "o-", label="I04: median |V|/I over the disk")
a2.semilogy(x, pk, "^-", color="tab:red", label="|V/I| at the brightest point (storm)")
a2.axhline(1, color="k", ls="--", lw=1); a2.axhline(.1, color="tab:orange", ls=":", lw=1)
a2.text(75, .115, "I04 fail limit 0.10", color="tab:orange", fontsize=8)
a2.set_xlabel("Frequency (MHz)"); a2.set_ylabel("|V/I| (median over frames)"); a2.legend(loc="upper left")
a2.text(1, -0.2, MADE, transform=a2.transAxes, ha="right", fontsize=8)
fig.tight_layout(); fig.savefig(OUT + "03_test_vs_frequency.svg"); fig.savefig(OUT + "03_test_vs_frequency.png", dpi=110)
print("ok")
