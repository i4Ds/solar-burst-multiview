"""Figures of the shared leakage table test, 27 Aug 2014 (leakage_scale_trial.py with a table channel).
Run in the folder with maps_*.npz and results_*.json: python leakage_shared_table_figs.py <outdir>"""
import datetime, json, sys
import numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.rcParams.update({"svg.fonttype": "none", "font.size": 10})
OUT = sys.argv[1]; made = "figure made " + datetime.date.today().strftime("%-d %b %Y")
F = {169: 216.31, 170: 217.60}; R = {}; M = {}
for t in ("169", "170", "170_table169", "169_table170"):
    R[t] = json.load(open(f"results_{t}.json")); M[t] = np.load(f"maps_{t}.npz")
COL = [(169, "169", "noD", "no leakage table"), (169, "169", "scaled", "its own table"), (169, "169_table170", "scaled", "table of 217.60 MHz"),
       (170, "170", "noD", "no leakage table"), (170, "170", "scaled", "its own table"), (170, "170_table169", "scaled", "table of 216.31 MHz")]
fig, ax = plt.subplots(3, 6, figsize=(17, 9.2), layout="constrained")
for j, (c, t, k, name) in enumerate(COL):
    h = R[t][f"{c}_{k}_mean_hdr"]; r = h["RSUN_OBS"]; dx = h["CDELT1"]; dy = h["CDELT2"]
    x = M[t][f"{c}_{k}_mean"] * 1.222e6 / ((F[c] / 1e3) ** 2 * h["BMAJ"] * h["BMIN"] * 3600 ** 2) / 1e6
    ny, nx = x[0].shape; yy, xx = np.mgrid[:ny, :nx]; rad = np.hypot((xx - h["CRPIX1"] + 1) * dx, (yy - h["CRPIX2"] + 1) * dy) / r
    e = [-(h["CRPIX1"] - .5) * dx / r, (nx - h["CRPIX1"] + .5) * dx / r, -(h["CRPIX2"] - .5) * dy / r, (ny - h["CRPIX2"] + .5) * dy / r]
    pk = np.unravel_index(np.nanargmax(np.where(rad < 2, x[0], -9)), x[0].shape); disk = rad < .8
    for i in range(3):
        a = ax[i, j]
        if i == 0:
            im0 = a.imshow(x[0], origin="lower", extent=e, cmap="jet", vmin=0, vmax=1.6)
            txt, c2 = f"noise storm {x[0][pk]:.0f} MK\ndisk {np.nanmedian(x[0][disk]):.2f} MK", "w"
        else:
            s = {1: 1, 2: 3}[i]; q = np.where((x[0] > .1) & (rad < 2), 100 * x[s] / x[0], np.nan)
            im1 = a.imshow(q, origin="lower", extent=e, cmap="RdBu_r", vmin=-40, vmax=40); txt, c2 = f"noise storm {q[pk]:+.0f} %", "k"
        a.add_patch(plt.Circle((0, 0), 1, fill=False, color=c2, lw=.8, ls=":")); a.text(.03, .03, txt, color=c2, transform=a.transAxes, fontsize=9.5)
        a.set_xlim(-2, 2); a.set_ylim(-2, 2); a.set_xticks([]); a.set_yticks([])
    ax[0, j].set_title(f"{F[c]:.2f} MHz\n{name}", fontsize=11)
for i, l in enumerate(("brightness", "linear polarisation Q / I", "circular polarisation V / I")): ax[i, 0].set_ylabel(l, fontsize=11)
fig.colorbar(im0, ax=ax[0], label="million K"); fig.colorbar(im1, ax=ax[1:], label="percent of the brightness", shrink=.7)
fig.suptitle(f"27 August 2014 (1093148224): which leakage table is wrong? Mean of 28 maps; brightness restored wherever a table is used ({made})")
fig.savefig(f"{OUT}/shared_table_maps.png", dpi=110); fig.savefig(f"{OUT}/shared_table_maps.svg"); plt.close(fig)

t = np.arange(28) * 10 + 5; fig, ax = plt.subplots(1, 3, figsize=(16, 5.2), sharex=True)
for j, c in enumerate(F):
    for (cc, tg, k, name), col in zip([z for z in COL if z[0] == c], ("tab:green", "tab:red" if c == 170 else "tab:blue", "tab:blue" if c == 170 else "tab:red")):
        ax[j].plot(t, -100 * np.array(R[tg][f"{c}_{k}"]["srcV"]), "o-", ms=3, color=col, label=name)   # sign as in the corrected maps
    ax[j].axhline(0, color="grey", lw=.6); ax[j].set_ylim(-12, 40); ax[j].set_title(f"Noise storm, circular polarisation, {F[c]:.2f} MHz"); ax[j].set_ylabel("V / I (%)"); ax[j].legend(fontsize=9)
q = lambda c, tg, k: np.array(R[tg][f"{c}_{k}"]["quiet"])
for name, a, b, col in (("no leakage table", (169, "169", "noD"), (170, "170", "noD"), "tab:green"), ("each its own table, as now", (169, "169", "D"), (170, "170", "D"), "tab:red"),
                        ("216.31 MHz table for both, brightness restored", (169, "169", "scaled"), (170, "170_table169", "scaled"), "tab:blue")):
    y = q(*b) / q(*a); ax[2].plot(t, y, "o-", ms=3, color=col, label=f"{name}: {np.median(y):.2f}")
ax[2].axhspan(.95, 1.07, color=".9", zorder=0); ax[2].set_ylim(.7, 1.1); ax[2].legend(fontsize=9, loc="lower left"); ax[2].set_title("Quiet disk, 217.60 / 216.31 MHz\n(grey: quiet-Sun range 0.95-1.07)")
for a in ax: a.set_xlabel("seconds after 04:16:54 UT (dotted: burst 04:19:55)"); a.axvline(185, color=".6", lw=.8, ls=":")
fig.suptitle(f"27 August 2014: the 217.60 MHz table (red) removes the noise storm's polarisation in both channels ({made}; before the primary-beam correction)")
fig.tight_layout(); fig.savefig(f"{OUT}/shared_table_time.png", dpi=110); fig.savefig(f"{OUT}/shared_table_time.svg")
