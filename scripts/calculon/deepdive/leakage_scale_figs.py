"""Figures of the brightness-preserving leakage trial (leakage_scale_trial.py).
Run in a folder with <obsid>/maps_<c>.npz and <obsid>/results_<c>.json: python leakage_scale_figs.py <outdir>"""
import datetime, json, sys
import numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.rcParams.update({"svg.fonttype": "none", "font.size": 10})
OUT = sys.argv[1]; made = "figure made " + datetime.date.today().strftime("%-d %b %Y")
DAYS = {"1093148224": ("27 August 2014", "aug27", {169: 216.31, 170: 217.60}),
        "1094959208": ("17 September 2014", "sep17", {139: 177.91, 140: 179.20})}
T0 = {"1093148224": "04:16:54", "1094959208": "03:19:58"}
CASES = (("noD", "without the leakage\ncorrection", "tab:green"), ("D", "leakage correction\nas now", "tab:red"),
         ("scaled", "trial: with it,\nbrightness restored", "tab:orange"))
series = {}
for o, (day, tag, chans) in DAYS.items():
    R = {c: json.load(open(f"{o}/results_{c}.json")) for c in chans}
    M = {c: np.load(f"{o}/maps_{c}.npz") for c in chans}
    def tb(c, k, nm):
        h = R[c][f"{c}_{k}_{nm}_hdr"]
        return M[c][f"{c}_{k}_{nm}"] * 1.222e6 / ((chans[c] / 1e3) ** 2 * h["BMAJ"] * h["BMIN"] * 3600 ** 2) / 1e6, h
    def show(ax, x, h, **kw):
        ny, nx = x.shape; r = h["RSUN_OBS"]; dx, dy = h["CDELT1"], h["CDELT2"]
        e = [-(h["CRPIX1"] - .5) * dx / r, (nx - h["CRPIX1"] + .5) * dx / r, -(h["CRPIX2"] - .5) * dy / r, (ny - h["CRPIX2"] + .5) * dy / r]
        im = ax.imshow(x, origin="lower", extent=e, **kw)
        ax.set_xlim(-2, 2); ax.set_ylim(-2, 2); ax.set_xticks([]); ax.set_yticks([])
        ax.add_patch(plt.Circle((0, 0), 1, fill=False, color="w" if kw["cmap"] == "jet" else "k", lw=.8, ls=":")); return im
    burst = {c: R[c][f"{c}_brightest_frame"] for c in chans}
    # brightness maps
    fig, ax = plt.subplots(2, 6, figsize=(17, 6.6), layout="constrained")
    for i, c in enumerate(chans):
        for g, (nm, lab) in enumerate((("quiet", "quiet moment (map 11 of 28)"), ("burst", f"brightest moment (map {burst[c]+1} of 28)"))):
            for j, (k, name, col) in enumerate(CASES):
                x, h = tb(c, k, nm); a = ax[i, 3 * g + j]; im = show(a, x[0], h, cmap="jet", vmin=0, vmax=1.6)
                a.set_title(((lab + "\n") if (i == 0 and j == 1) else "\n" if i == 0 else "") + (name if i == 0 else ""), fontsize=9.5)
                a.text(.03, .03, f"peak {np.nanmax(x[0]):.1f} MK", color="w", transform=a.transAxes, fontsize=9)
        ax[i, 0].set_ylabel(f"{chans[c]:.2f} MHz", fontsize=12)
    fig.colorbar(im, ax=ax, label="brightness temperature (million K)", shrink=.8)
    fig.suptitle(f"{day} ({o}): brightness, corrected for the primary beam, solar north up, dotted circle = solar limb ({made})")
    fig.savefig(f"{OUT}/{tag}_brightness.png", dpi=110); fig.savefig(f"{OUT}/{tag}_brightness.svg"); plt.close(fig)
    # polarisation, mean of 28 maps
    fig, ax = plt.subplots(3, 6, figsize=(17, 9), layout="constrained")
    for g, c in enumerate(chans):
        for i, (k, name, col) in enumerate(CASES):
            x, h = tb(c, k, "mean"); ny, nx = x[0].shape; yy, xx = np.mgrid[:ny, :nx]
            m = np.hypot(xx - h["CRPIX1"] + 1, yy - h["CRPIX2"] + 1) * h["CDELT1"] < 2 * h["RSUN_OBS"]
            ok = m & (x[0] > .1)
            for j, s in enumerate(("Q", "U", "V")):
                a = ax[i, 3 * g + j]; im = show(a, np.where(ok, 100 * x[j + 1] / x[0], np.nan), h, cmap="RdBu_r", vmin=-40, vmax=40)
                a.text(.03, .03, f"Sun: {100*np.nansum(x[j+1][m])/np.nansum(x[0][m]):+.1f} %", transform=a.transAxes, fontsize=9)
                if i == 0: a.set_title(f"{chans[c]:.2f} MHz\nStokes {s} / I", fontsize=10.5)
            if g == 0: ax[i, 0].set_ylabel(name, fontsize=10.5)
    fig.colorbar(im, ax=ax, label="percent of the brightness", shrink=.8)
    fig.suptitle(f"{day} ({o}): polarisation, mean of the 28 maps, corrected for the primary beam; where the Sun is brighter than 0.1 MK ({made})")
    fig.savefig(f"{OUT}/{tag}_polarisation.png", dpi=110); fig.savefig(f"{OUT}/{tag}_polarisation.svg"); plt.close(fig)
fig, ax = plt.subplots(2, 3, figsize=(16, 8.2)); t = np.arange(28) * 10 + 5
for i, (o, (day, tag, chans)) in enumerate(DAYS.items()):
    R = {c: json.load(open(f"{o}/results_{c}.json")) for c in chans}; a, b = chans
    for k, name, col in CASES:
        q = {c: np.array(R[c][f"{c}_{k}"]["quiet"]) / 1e3 for c in chans}; n = name.replace("\n", " "); ls = "--" if k == "noD" else "-"
        for j, c in enumerate(chans): ax[i, j].plot(t, q[c], ls, marker="o", ms=3, color=col, zorder=3 if k == "noD" else 2)
        ax[i, 2].plot(t, q[b] / q[a], ls, marker="o", ms=3, color=col, zorder=3 if k == "noD" else 2, label=f"{n}: median {np.median(q[b]/q[a]):.2f}")
    for j, c in enumerate(chans): ax[i, j].set_title(f"{day}, {chans[c]:.2f} MHz"); ax[i, j].set_ylabel("flux of the quiet disk (kJy)"); ax[i, j].set_ylim(0)
    ax[i, 2].axhspan(.95, 1.07, color=".9", zorder=0); ax[i, 2].set_title(f"{day}: ratio of the two channels\n(grey: quiet-Sun range 0.95-1.07)")
    ax[i, 2].legend(fontsize=8.5, loc="center" if i else "lower left"); ax[i, 2].set_ylim((.7, 1.1) if i == 0 else (.8, 1.65))
    for x in ax[i]: x.set_xlabel(f"seconds after {T0[o]} UT")
fig.suptitle(f"Leakage correction with the brightness restored: result of the trial, 28 maps of 10 s ({made})")
fig.tight_layout(); fig.savefig(f"{OUT}/flux_ratio.png", dpi=110); fig.savefig(f"{OUT}/flux_ratio.svg")
