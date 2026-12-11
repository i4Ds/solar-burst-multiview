#!/usr/bin/env python3
"""4 December 2015, pair 76-77 (97.28 / 98.56 MHz) followed through every P-AIRCARS step.

Input: the keep-intermediates rerun (TAG 1133236216_ch76-77_keep, Cen A interference flagged), measured on
calculon by scripts/calculon/dec4_aia24/ch77_steps.py, ch77_polrounds.py and ch77_dterms.py and copied to
data/quiet2015/dec4_ch77_steps/ (steps.npz, dterms.npz, polrounds.log).

    python scripts/dec4_ch77_steps_fig.py  -> figures/quiet2015/dec4_ch77_steps/*.png
"""
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Circle

from solarburst.config import REPO_ROOT

D = REPO_ROOT / "data/quiet2015/dec4_ch77_steps"
OUT = REPO_ROOT / "figures/quiet2015/dec4_ch77_steps"
OUT.mkdir(parents=True, exist_ok=True)
z = np.load(D / "steps.npz")
dt = np.load(D / "dterms.npz")
RS = 958.0
COL = {76: "tab:blue", 77: "tab:red"}
LAB = {76: "97.28 MHz", 77: "98.56 MHz"}


def g(c, k):
    return z[f"c{c}_{k}"]


def rat(k, clean=slice(1, 5)):
    """98.56/97.28 ratio of the median over the clean fine channels (1-4 of 6; edge channels are partly flagged)."""
    a, b = np.atleast_1d(g(77, k)), np.atleast_1d(g(76, k))
    if a.size > 1:
        a, b = a[clean], b[clean]
    return np.nanmedian(a) / np.nanmedian(b)


# ----------------------------------------------------------------------------- 1. step chart
steps = [("Sun\nraw", rat("sun_DATA"), None, "raw"),
         ("Cen A\nraw", rat("cal_DATA"), None, "basic"),
         ("Cen A\nmodel", rat("cal_MODEL_DATA"), None, "basic"),
         ("Cen A\nbandpass", rat("bp_att"), None, "basic"),
         ("Sun,\nCen A cal", rat("sun_CORRECTED_DATA"), None, "basic")]
for r in range(10):
    steps.append((f"int {r}\n{'p' if r < 4 else 'ap'}", g(77, f"int{r}_flux") / g(76, f"int{r}_flux"), r, "int"))
for r in range(8):
    steps.append((f"pol {r}", g(77, f"pol{r}_flux") / g(76, f"pol{r}_flux"), r, "pol"))
steps.append(("final\n10 s", g(77, "img_flux") / g(76, "img_flux"), None, "fin"))
steps.append(("beam-\ncorr.", g(77, "pbc_flux") / g(76, "pbc_flux"), None, "fin"))
x = np.arange(len(steps))
phase = {"raw": ("raw data", "0.92"), "basic": ("Cen A basic calibration", "#e8f0fa"),
         "int": ("intensity self-cal (CASA gaincal / bandpass)", "#eaf6ea"),
         "pol": ("polarisation self-cal (QuartiCal 'D', complex)", "#fbe9e9"), "fin": ("final imaging", "#f3eefa")}

fig, (a1, a2) = plt.subplots(2, 1, figsize=(17, 9), sharex=True, constrained_layout=True,
                             gridspec_kw=dict(height_ratios=[1.2, 1]))
for ph, (name, colr) in phase.items():
    idx = [i for i, s in enumerate(steps) if s[3] == ph]
    for a in (a1, a2):
        a.axvspan(idx[0] - 0.5, idx[-1] + 0.5, color=colr, alpha=0.6 if ph != "raw" else 0.25, lw=0)
    a1.text(np.mean(idx), 41.5, name, ha="center", va="top", fontsize=10, wrap=True)
for c in (76, 77):
    xi = [i for i, s in enumerate(steps) if s[3] in ("int", "pol", "fin")]
    keys = [f"int{r}_flux" for r in range(10)] + [f"pol{r}_flux" for r in range(8)] + ["img_flux", "pbc_flux"]
    a1.plot(xi, [g(c, k) / 1e3 for k in keys], "o-", color=COL[c], label=LAB[c])
a1.set_ylabel("Stokes I flux within 2 R$_\\odot$ (kJy)")
a1.set_ylim(22, 42)
a1.legend(loc="center left")
a1.set_title("4 Dec 2015, P-AIRCARS step by step: flux of 97.28 and 98.56 MHz (selfcal images: 4 min; final: 10 s at 03:52:26.5 UT)")
a1.annotate("first QuartiCal 'D' solve\napplied: 97.28 x1.10,\n98.56 x1.39", xy=(16, g(77, "pol1_flux") / 1e3),
            xytext=(11.2, 37), arrowprops=dict(arrowstyle="->"), fontsize=10)
r = [s[1] for s in steps]
a2.plot(x, r, "ko-")
a2.axhline(1, color="0.4", lw=0.8)
a2.axhspan(0.97, 1.03, color="tab:green", alpha=0.15, lw=0)
for i, v in enumerate(r):
    a2.text(i, v + 0.012, f"{v:.2f}", ha="center", fontsize=8)
a2.set_ylabel("98.56 / 97.28 MHz")
a2.set_ylim(0.9, 1.32)
a2.set_xticks(x, [s[0] for s in steps], fontsize=8)
a2.text(0.2, 1.29, "Before imaging: ratio of median visibility amplitudes (raw units cancel).\n"
        "From 'int 0': ratio of image flux within 2 R$_\\odot$. Green band: 1 ± 3 %.", fontsize=9, va="top")
fig.savefig(OUT / "dec4_ch77_steps.png", dpi=80)
plt.close(fig)

# ----------------------------------------------------------------------------- 2. image strip
cols = [("int0_img", "int 0 (p)", 88.3), ("int3_img", "int 3 (p)", 88.3), ("int4_img", "int 4 (ap)", 88.3),
        ("int9_img", "int 9 (ap, last)", 88.3), ("pol0_img", "pol 0", 88.3), ("pol1_img", "pol 1", 88.3),
        ("pol7_img", "pol 7 (last)", 88.3), ("img_img", "final 10 s", 65.3), ("pbc_img", "final, beam-corr.", 65.3)]
fig, ax = plt.subplots(2, len(cols), figsize=(22, 5.6), constrained_layout=True)
for i, c in enumerate((76, 77)):
    for j, (k, t, pix) in enumerate(cols):
        if c == 77 and k.startswith("int"):
            pix = 87.1  # wsclean picks the cell size per channel in self-cal
        d = g(c, k)
        n = d.shape[0]
        e = np.array([-n / 2, n / 2, -n / 2, n / 2]) * pix / RS
        im = ax[i, j].imshow(d, origin="lower", extent=e, cmap="inferno", vmin=0, vmax=950)
        ax[i, j].set_xlim(-2.3, 2.3); ax[i, j].set_ylim(-2.3, 2.3)
        ax[i, j].add_patch(Circle((0, 0), 1, fill=False, color="w", lw=0.6, ls=":"))
        ax[i, j].set_xticks([]); ax[i, j].set_yticks([])
        kk = k.replace("_img", "")
        ax[i, j].text(0.03, 0.04, f"peak {g(c, kk + '_peak'):.0f}\nflux {g(c, kk + '_flux') / 1e3:.1f} kJy",
                      transform=ax[i, j].transAxes, color="w", fontsize=8)
        if i == 0:
            ax[i, j].set_title(t, fontsize=10)
    ax[i, 0].set_ylabel(LAB[c], fontsize=11)
fig.colorbar(im, ax=ax, shrink=0.8, label="Jy/beam (one scale for all)")
fig.suptitle("Stokes I image after each P-AIRCARS stage (dotted: 1 R$_\\odot$; selfcal images not beam-corrected)")
fig.savefig(OUT / "dec4_ch77_images.png", dpi=80)
plt.close(fig)

# ----------------------------------------------------------------------------- 3. polarisation self-cal mechanics
rows = {}
for line in (D / "polrounds.log").read_text().splitlines():
    m = re.match(r"(\d+) (int|pol) (\S+)\s+DATA XX/YY\s+(\S+)\s+(\S+) \| MODEL\s+(\S+)\s+(\S+) \| CORR\s+(\S+)\s+(\S+)", line)
    if m:
        rows[(int(m[1]), m[2], m[3])] = [float(v) for v in m.groups()[3:]]
fig, ax = plt.subplots(2, 3, figsize=(19, 10), constrained_layout=True)
# a) XX and YY through the polarisation rounds
a = ax[0, 0]
rr = [f"round{i}" for i in range(1, 8)]
for c in (76, 77):
    for p, ls in ((0, "-"), (1, "--")):
        a.plot(range(1, 8), [rows[(c, "pol", r)][4 + p] / 1e3 for r in rr], ls, marker="o", color=COL[c],
               label=f"{LAB[c]} {'XX' if p == 0 else 'YY'} corrected")
        a.plot(range(1, 8), [rows[(c, "pol", r)][2 + p] / 1e3 for r in rr], ls, marker="x", color=COL[c], alpha=0.45,
               label=f"{LAB[c]} {'XX' if p == 0 else 'YY'} model")
    a.axhline(rows[(c, "int", "lastround")][4] / 1e3, color=COL[c], lw=0.8, ls=":")
a.set_xlabel("snapshot taken at start of polarisation round")
a.set_ylabel("Re V, median over 10-100 m baselines (k, Jy-like)")
a.set_title("a) visibilities through the polarisation self-cal\n(dotted: end of intensity self-cal, XX)")
a.legend(fontsize=7, ncol=2)
# b) gain histogram round 0
a = ax[0, 1]
bins = np.linspace(0, 1.8, 61)
for c in (76, 77):
    gx = dt[f"c{c}_r0_gxx"].ravel(); gy = dt[f"c{c}_r0_gyy"].ravel()
    a.hist(gx[np.isfinite(gx)], bins, histtype="step", color=COL[c], lw=1.8, label=f"{LAB[c]} |g$_{{xx}}$|")
    a.hist(gy[np.isfinite(gy)], bins, histtype="step", color=COL[c], ls="--", label=f"{LAB[c]} |g$_{{yy}}$|")
a.axvline(1, color="k", lw=0.8)
a.set_xlabel("|gain| after P-AIRCARS matrix normalisation (128 tiles x 6 channels)")
a.set_ylabel("count")
a.set_title("b) first QuartiCal 'D' solution (pol round 0)")
a.legend(fontsize=8)
# c) flux factor per round
a = ax[0, 2]
for c in (76, 77):
    for p, ls, nm in (("gxx", "-", "XX"), ("gyy", "--", "YY")):
        ff = []
        for r in range(8):
            G = dt[f"c{c}_r{r}_{p}"][0]  # nchan, nant
            ff.append(np.nanmedian([np.nanmedian((1 / np.outer(v, v))[np.triu_indices(len(v), 1)]) for v in G]))
        a.plot(range(8), ff, ls, marker="o", color=COL[c], label=f"{LAB[c]} {nm}")
a.axhline(1, color="k", lw=0.8)
a.set_xlabel("polarisation self-cal round")
a.set_ylabel("median 1/(|g$_i$||g$_j$|) over baselines")
a.set_title("c) flux factor that applying the solution puts on the data")
a.legend(fontsize=8)
# d) per-tile gains, round 0
for i, c in enumerate((76, 77)):
    a = ax[1, i]
    G = dt[f"c{c}_r0_gxx"][0]; H = dt[f"c{c}_r0_gyy"][0]
    for ch in range(G.shape[0]):
        a.plot(G[ch], ".", color=COL[c], ms=4, alpha=0.6, label="|g$_{xx}$|" if ch == 0 else None)
        a.plot(H[ch], "x", color="0.4", ms=3, alpha=0.5, label="|g$_{yy}$|" if ch == 0 else None)
    a.axhline(1, color="k", lw=0.8)
    a.set_ylim(0, 1.8)
    a.set_xlabel("tile index")
    a.set_ylabel("|gain|")
    a.set_title(f"{'d' if c == 76 else 'e'}) {LAB[c]}: per-tile gains, pol round 0 (6 fine channels)")
    a.legend(fontsize=8)
# f) text
a = ax[1, 2]
a.axis("off")
a.text(0, 1, "What the polarisation self-cal does each round\n"
       "(P-AIRCARS selfcal_utils.py, run with --pol IQUV + polcal):\n\n"
       "1. image I, Q, U, V with wsclean\n"
       "2. primary-beam-correct image and model (FEE beam)\n"
       "3. measure I->Q, U, V leakage on the disc, subtract it\n"
       "4. undo the primary-beam correction, re-predict MODEL_DATA\n"
       "5. QuartiCal solve: terms [D], D.type = complex\n"
       "   (per-tile complex XX and YY gains, 240 s, 160 kHz,\n"
       "    baselines 30-3000 λ)\n"
       "6. matrix normalisation (Kansabanik et al. 2022, eq. 21)\n"
       "7. apply -> CORRECTED_DATA\n\n"
       "Measured: the solution of step 5-6 has median |g| < 1,\n"
       "most at 98.56 MHz (XX median 0.885, 5-95 % range\n"
       "0.33-1.22, against 0.885-1.05 at 97.28 MHz).\n"
       "Applying it raises the Sun's flux: x1.09 at 97.28 MHz,\n"
       "x1.22 (XX) / x1.11 (YY) at 98.56 MHz in round 0.\n"
       "Later rounds keep the raised scale (the model is\n"
       "re-predicted from the raised image).\n\n"
       "Why the 98.56 MHz gains scatter so much: not confirmed.",
       va="top", fontsize=10.5, family="monospace")
fig.suptitle("4 Dec 2015, 97.28 vs 98.56 MHz: the polarisation self-cal step that changes the Stokes I flux scale")
fig.savefig(OUT / "dec4_ch77_polselfcal.png", dpi=80)
plt.close(fig)

# ----------------------------------------------------------------------------- 4. Cen A basic calibration
fig, ax = plt.subplots(1, 3, figsize=(19, 4.8), constrained_layout=True)
for c in (76, 77):
    f = g(c, "cal_freq")
    ax[0].plot(f, g(c, "cal_DATA"), "o-", color=COL[c], label=f"{LAB[c]} raw DATA")
    ax[0].plot(f, g(c, "cal_MODEL_DATA") / 2, "s--", color=COL[c], alpha=0.5, label=f"{LAB[c]} model / 2")
    ax[0].plot(f, g(c, "cal_CORRECTED_DATA") / 2, "^:", color=COL[c], alpha=0.8, label=f"{LAB[c]} corrected / 2")
    ax[1].plot(f, g(c, "bp_r1"), "x--", color=COL[c], alpha=0.5, label=f"{LAB[c]} bandpass round 1")
    ax[1].plot(f, g(c, "bp_final"), "o-", color=COL[c], label=f"{LAB[c]} bandpass final")
    fs = g(c, "sun_freq")
    ax[2].plot(fs, g(c, "sun_DATA") * 45, "o-", color=COL[c], label=f"{LAB[c]} raw x 45")
    ax[2].plot(fs, g(c, "sun_CORRECTED_DATA"), "s--", color=COL[c], label=f"{LAB[c]} after Cen A cal")
ax[0].set_title("Cen A scan: |V| median, all baselines")
ax[1].set_title("Cen A bandpass |g| (median over tiles, XX+YY)")
ax[2].set_title("Sun: |(XX+YY)/2| median, 10-100 m baselines")
for a in ax:
    a.set_xlabel("MHz"); a.legend(fontsize=7)
ax[0].text(0.02, 0.97, "Flagged in the Cen A MS: 98.0, 98.16, 98.8, 98.96 MHz.\nIn the calibrator MS P-AIRCARS splits from it,\n98.16 and 98.96 stay flagged, 98.8 is only 4 % flagged.",
           transform=ax[0].transAxes, va="top", fontsize=8)
fig.suptitle("Basic calibration on Cen A: the two channels end up within 2-4 % of each other (edge channels partly flagged)")
fig.savefig(OUT / "dec4_ch77_basiccal.png", dpi=80)
plt.close(fig)
print("\n".join(str(p) for p in sorted(OUT.glob("*.png"))))
for s in steps:
    print(f"{s[0]!r:35s} {s[1]:.3f}")
