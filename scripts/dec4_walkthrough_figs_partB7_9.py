#!/usr/bin/env python3
"""Figures for sections B7 (polarisation self-calibration), B8 (the final image) and B9 (the two frequencies
through the pipeline) of docs/paircars-walkthrough-dec4.md, 4 Dec 2015, coarse channels 76/77.

Reads only files on this Mac (read only), under P-AIRCARS-data/walkthrough/paircars (override with PAIRCARS_P):
- work/<RUN>/20151204/*_target/*_selfcal_pol/: polarisation self-cal images (*_IQUV_image.fits,
  _model, _residual; the raw wsclean image of each round, before beam and leakage correction), QuartiCal tables
  (*_selfcal_<r>.dcal, zarr) and measured leakages (*.leakage.npy)
- work/.../*_selfcal_int/: intensity self-cal images (rounds 0 and 9)
- work/.../logs/imaging_1133236216_ch_7[67].log: the wsclean command of the final image
- out/<RUN>/20151204/1133236216_target/: caltables (final gcal, dcal), ms_flags
  (flag versions of the 2 s target MS), flag_summary, imagedir_*/images, models, residuals, pbcor_images, final_hpcs
- data/1133236216_ch76-77/1133236216_ch76-77.ms: raw Sun MS (time grid, short-baseline amplitude, phase centre,
  baseline order)
and from this repo data/quiet2015/dec4_aia24{,_nopol}/*.npz (the 24-channel runs with and without the
polarisation self-calibration) for B9.

Writes SVG (real text) to figures/quiet2015/dec4_walkthrough/B7_*.svg, B8_*.svg, B9_*.svg, and PNG copies for
checking to the directory given by WT_PNG_DIR (default: none).

    conda run -n solar-burst-multiview python scripts/dec4_walkthrough_figs_partB7_9.py
"""
import glob
import os
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import zarr
from astropy.io import fits
from astropy.time import Time
from casacore.tables import table
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch

from solarburst.config import REPO_ROOT

plt.rcParams["svg.fonttype"] = "none"
plt.rcParams["font.size"] = 10

P = os.environ.get("PAIRCARS_P", str(REPO_ROOT.parent / "P-AIRCARS-data/walkthrough/paircars"))
# Pipeline run the figures are made from (WT_RUN): the fixed P-AIRCARS run that keeps the Cen A flags.
# The original run with the flags lost is 1133236216_ch76-77_keep.
RUN = os.environ.get("WT_RUN", "1133236216_ch76-77_cenaflag")
W = glob.glob(f"{P}/work/{RUN}/20151204/*_target")[0]
O = f"{P}/out/{RUN}/20151204/1133236216_target"
IMD = glob.glob(f"{O}/imagedir_*_iquv")[0]
RAW = f"{P}/data/1133236216_ch76-77/1133236216_ch76-77.ms"
FIG = REPO_ROOT / "figures/quiet2015/dec4_walkthrough"
PNG = os.environ.get("WT_PNG_DIR")
CHANS = (76, 77)
CH = {76: "97.28 MHz", 77: "98.56 MHz"}
FS = {76: "97.28", 77: "98.56"}
COL = {76: "tab:blue", 77: "tab:red"}
RSUN = 958.0                     # arcsec, optical radius (as in walkthrough/wt.py)
KB, C = 1.380649e-23, 299792458.0
NBL = 8256                       # rows per time step: 8128 cross + 128 auto
BAD = "Tile034,Tile075,Tile102,Tile107,Tile121,Tile142,Tile144,Tile157,Tile163,Tile166".split(",")  # flagging log


def save(fig, name):
    fig.savefig(FIG / name, dpi=150)
    if PNG:
        os.makedirs(PNG, exist_ok=True)
        fig.savefig(f"{PNG}/{name.replace('.svg', '.png')}", dpi=80)
    plt.close(fig)
    print(FIG / name)


def polfile(c, r, kind="image"):
    return glob.glob(f"{W}/*ch_{c}*selfcal_pol/*selfcal_{r}_IQUV_{kind}.fits")[0]


def intfile(c, r):
    return glob.glob(f"{W}/*ch_{c}*selfcal_int/*selfcal_{r}_I_image.fits")[0]


def final(c, kind="images"):
    return glob.glob(f"{IMD}/{kind}/*freq_{FS[c]}_*.fits")[0]


def plane(fn, s=0):
    d = np.squeeze(fits.getdata(fn)).astype(float)
    return d[s] if d.ndim == 3 else d


def stats(fn, s=0):
    """Peak (Jy/beam), flux within 2 R_sun of the phase centre (Jy), peak T_B (MK, Rayleigh-Jeans, Gaussian beam)."""
    h = fits.getheader(fn); d = plane(fn, s)
    pix = abs(h["CDELT1"]) * (1 if h["CTYPE1"].startswith("HP") else 3600)
    om = np.pi * np.radians(h["BMAJ"]) * np.radians(h["BMIN"]) / (4 * np.log(2))
    bpix = om / np.radians(pix / 3600) ** 2
    yy, xx = np.mgrid[:d.shape[0], :d.shape[1]]
    r = np.hypot(xx - (h["CRPIX1"] - 1), yy - (h["CRPIX2"] - 1)) * pix
    nu = float(re.search(r"freq_([\d.]+)", fn).group(1)) * 1e6 if "freq_" in fn else h["CRVAL3"]
    tb = np.nanmax(d) * 1e-26 * C ** 2 / (2 * KB * nu ** 2 * om) / 1e6
    return dict(peak=float(np.nanmax(d)), flux=float(np.nansum(d[r < 2 * RSUN]) / bpix), tb=tb, pix=pix)


def extent(fn, unit=RSUN):
    h = fits.getheader(fn)
    pix = abs(h["CDELT1"]) * (1 if h["CTYPE1"].startswith("HP") else 3600) / unit
    n1, n2 = h["NAXIS1"], h["NAXIS2"]
    return [(-(h["CRPIX1"] - 1) - 0.5) * pix, (n1 - h["CRPIX1"] + 0.5) * pix,
            (-(h["CRPIX2"] - 1) - 0.5) * pix, (n2 - h["CRPIX2"] + 0.5) * pix]


def show(ax, fn, s=0, title="", half=2.5, cbar=True, label="Jy/beam", ylab=True, **kw):
    """Image plane s, axes in solar radii from the phase centre (the Sun). RA increases to the left as on the sky."""
    im = ax.imshow(plane(fn, s), origin="lower", extent=extent(fn), **kw)
    ax.add_patch(Circle((0, 0), 1, fill=False, color="w" if kw.get("cmap", "inferno") == "inferno" else "k", lw=0.8, ls=":"))
    ax.set_xlim(-half, half); ax.set_ylim(-half, half)
    ax.set_title(title, fontsize=10)
    ax.set_xlabel("x (R☉)")
    if ylab:
        ax.set_ylabel("y (R☉)")
    if cbar:
        plt.colorbar(im, ax=ax, fraction=0.046, pad=0.03, label=label)
    return im


def dcal(path):
    """QuartiCal table: Jones (chan, ant, 2, 2), flagged = nan; one time interval here."""
    g = zarr.open_group(path.rstrip("/") + "/D/D_0", mode="r")
    x = np.asarray(g["gains"][:])[0, :, :, 0, :].astype(complex)
    fl = np.asarray(g["gain_flags"][:])[0, :, :, 0].astype(bool)
    x[fl] = np.nan
    return x.reshape(*x.shape[:2], 2, 2)


def poldcal(c, r):
    return dcal(glob.glob(f"{W}/*ch_{c}*selfcal_pol/*selfcal_{r}.dcal")[0])


def flux_factor(J, p, a=None):
    """Median over baselines and channels of 1/(|g_i||g_j|) for feed p (0 = XX, 1 = YY): the factor that
    applying the table puts on the visibilities. a: amplitudes to use instead of |J|."""
    amp = np.abs(J[:, :, p, p]) if a is None else a
    f = []
    for ci in range(amp.shape[0]):
        o = 1 / np.outer(amp[ci], amp[ci])
        f.append(np.nanmedian(o[np.triu_indices(amp.shape[1], 1)]))
    return float(np.nanmedian(f))


def baseline_factors(J, p):
    amp = np.abs(J[:, :, p, p]); out = []
    iu = np.triu_indices(amp.shape[1], 1)
    for ci in range(amp.shape[0]):
        out.append((1 / np.outer(amp[ci], amp[ci]))[iu])
    v = np.concatenate(out)
    return v[np.isfinite(v)]


def leakage(c):
    return np.load(glob.glob(f"{W}/*ch_{c}*selfcal_pol/*_selfcal_7.leakage.npy")[0], allow_pickle=True)[1]


def box(ax, x, y, w, h, text, fc="#eef3fb", ec="0.3", fs=9, **kw):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.01,rounding_size=0.015", fc=fc, ec=ec, lw=1))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, wrap=True, **kw)


def arrow(ax, x0, y0, x1, y1, color="0.3"):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=12, color=color, lw=1.2))


# ================================================================================ numbers used by several figures
FLUX = {c: {} for c in CHANS}
for c in CHANS:
    FLUX[c]["int0"] = stats(intfile(c, 0))["flux"]
    FLUX[c]["int9"] = stats(intfile(c, 9))["flux"]
    for r in range(8):
        FLUX[c][f"pol{r}"] = stats(polfile(c, r))["flux"]
    FLUX[c]["final"] = stats(final(c))["flux"]
    FLUX[c]["pbcor"] = stats(final(c, "pbcor_images"))["flux"]
J0 = {c: poldcal(c, 0) for c in CHANS}
JF = {c: dcal(f"{O}/caltables/selfcal_1133236216_ch_{c}.dcal") for c in CHANS}
LK = {c: leakage(c) for c in CHANS}

# ================================================================================ B7.1 (a) schematic of one round
fig, ax = plt.subplots(figsize=(14, 5.6))
ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
steps = [
    ("1. Image I, Q, U, V\n(wsclean, clean to 3σ)", "#eef3fb"),
    ("2. Divide out the\nprimary beam (E)\nimage and model", "#eef3fb"),
    ("3. Measure leakage:\nmedian Q/I, U/I, V/I\non the disc", "#fff4e0"),
    ("4. Subtract leakage\nfrom Q, U, V\n(I unchanged)", "#fff4e0"),
    ("5. Put the beam back;\nwsclean -predict\n→ MODEL_DATA", "#eef3fb"),
]
steps2 = [
    ("6. QuartiCal solve:\n2×2 Jones D per tile,\n240 s × 160 kHz", "#fde8e8"),
    ("7. Flag table:\n>10σ above median\n→ identity", "#fde8e8"),
    ("8. Normalise table:\nΣ‖gᵢA − 1‖² → min\n(see B7.2)", "#fde8e8"),
    ("9. Apply with QuartiCal\n→ CORRECTED_DATA", "#e8f6e8"),
]
w, h = 0.165, 0.2
for i, (t, fc) in enumerate(steps):
    x = 0.02 + i * 0.198
    box(ax, x, 0.66, w, h, t, fc=fc)
    if i:
        arrow(ax, x - 0.033, 0.76, x - 0.002, 0.76)
for i, (t, fc) in enumerate(steps2):
    x = 0.02 + 0.198 * 4 - i * 0.198
    box(ax, x, 0.30, w, h, t, fc=fc)
    if i:
        arrow(ax, x + w + 0.033, 0.40, x + w + 0.002, 0.40)
arrow(ax, 0.02 + 0.198 * 4 + w / 2, 0.66, 0.02 + 0.198 * 4 + w / 2, 0.505)
xr = 0.02 + 0.198 * 1
arrow(ax, xr, 0.40, 0.08, 0.40)
ax.annotate("", (0.02 + w / 2, 0.655), (0.08, 0.40), arrowprops=dict(arrowstyle="-|>", color="tab:green", lw=1.5,
                                                                      connectionstyle="arc3,rad=-0.4"))
ax.text(0.005, 0.53, "next round:\nimage the\ncorrected data", fontsize=9, color="tab:green")
ax.text(0.02, 0.94, "B7.1. One round of polarisation self-calibration (schematic, no data).\nBlue: imaging. Orange: the "
        "quiet-Sun assumption (almost unpolarised). Red: the gain table. Green: apply.", fontsize=11, va="center")
lk76, lk77 = LK[76][0], LK[77][0]
ax.text(0.02, 0.10,
        f"Round 0 in this run (measured leakage, step 3):  97.28 MHz  Q/I {100 * lk76[0]:+.1f} %, U/I {100 * lk76[1]:+.1f} %, "
        f"V/I {100 * lk76[2]:+.1f} %;   98.56 MHz  Q/I {100 * lk77[0]:+.1f} %, U/I {100 * lk77[1]:+.1f} %, V/I {100 * lk77[2]:+.1f} %.\n"
        "Rounds 1–2 solve one D per tile; then CORRECTED_DATA is copied into DATA and rounds 3–7 solve one D shared by all tiles.\n"
        "Step 6 solves a full 2×2 matrix, so it changes the feed gains (amplitudes) too, not only the leakage.",
        fontsize=9.5, va="bottom")
save(fig, "B7_1_round_flow.svg")

# ================================================================================ B7.1 (b) round 0: the images and the leakage
fig = plt.figure(figsize=(18, 8.6))
gs = fig.add_gridspec(2, 5, width_ratios=[1, 1, 1, 1, 1.25], wspace=0.35, hspace=0.45, left=0.04, right=0.98, top=0.83, bottom=0.07)
for i, c in enumerate(CHANS):
    fn = polfile(c, 0)
    h = fits.getheader(fn)
    I, Q, U, V = (plane(fn, s) for s in range(4))
    pix = abs(h["CDELT1"]) * 3600
    yy, xx = np.mgrid[:I.shape[0], :I.shape[1]]
    r = np.hypot(xx - (h["CRPIX1"] - 1), yy - (h["CRPIX2"] - 1)) * pix
    rms = np.nanstd(I[r > 50 * 60])                     # calc_leakage: rms outside a 50' radius
    om = np.pi * np.radians(h["BMAJ"]) * np.radians(h["BMIN"]) / (4 * np.log(2))
    tb = I * 1e-26 * C ** 2 / (2 * KB * h["CRVAL3"] ** 2 * om) / 1e6
    reg = (I >= 10 * rms) & (tb <= 1.0)
    show(fig.add_subplot(gs[i, 0]), fn, 0, f"{CH[c]}: Stokes I", cmap="inferno", vmin=0, vmax=700)
    for j, (s, nm) in enumerate(((1, "Q"), (2, "U"), (3, "V"))):
        a = fig.add_subplot(gs[i, j + 1])
        show(a, fn, s, f"Stokes {nm} (Jy/beam)", cmap="coolwarm", vmin=-25, vmax=25, ylab=False, label="")
        if j == 0:
            a.contour(reg.astype(float), [0.5], origin="lower", extent=extent(fn), colors="k", linewidths=1)
    a = fig.add_subplot(gs[i, 4])
    bins = np.linspace(-0.12, 0.12, 61)
    for k, (arr, nm, col) in enumerate(((Q, "Q/I", "tab:purple"), (U, "U/I", "tab:green"), (V, "V/I", "tab:orange"))):
        q = arr[reg] / I[reg]
        a.hist(q, bins, histtype="step", color=col, lw=1.5, label=f"{nm}: median {100 * np.median(q):+.1f} %")
        a.axvline(LK[c][0][k], color=col, ls="--", lw=1.2)
    a.axvline(0, color="k", lw=0.5)
    a.set_xlabel("ratio to Stokes I, per pixel"); a.set_ylabel("pixels")
    a.set_title(f"{CH[c]}: pixels inside the black contour\n(I ≥ 10σ and T_B ≤ 1 MK; {reg.sum()} pixels)", fontsize=10)
    a.legend(fontsize=8, title="this image (no beam corr.)\ndashed: pipeline's value", title_fontsize=8, loc="upper left")
fig.suptitle("B7.1. Polarisation round 0, steps 1–3: the images that go into the leakage measurement (data: the round-0 "
             "wsclean images the pipeline kept). Dotted: optical disc.\n"
             "The quiet Sun should be almost unpolarised, so the median of Q/I, U/I, V/I on the disc is taken as leakage from I. "
             "The pipeline measures it after dividing out the beam (step 2);\nhere it is measured on the image before that. "
             "The medians differ from the pipeline's (dashed) by up to 4 %, even in sign: the beam itself turns part of I into Q, "
             "which is why step 2 comes first.\nBlack contour: the region used (I ≥ 10σ, T_B ≤ 1 MK).", fontsize=10.5)
save(fig, "B7_1_round0_leakage.svg")

# ================================================================================ B7.2 normalisation
fig, ax = plt.subplots(1, 3, figsize=(17, 6.6), gridspec_kw=dict(width_ratios=[1.05, 1, 1]))
a = ax[0]
th = np.linspace(0, 2 * np.pi, 200)
a.plot(np.cos(th), np.sin(th), color="0.5", lw=0.8)
txt = []
for c in CHANS:
    g = J0[c][:, :, 0, 0].ravel(); g = g[np.isfinite(g)]
    a.plot(g.real, g.imag, ".", color=COL[c], ms=3, alpha=0.5, label=f"{CH[c]}: g_xx per tile and channel", rasterized=True)
    m = g.mean()
    a.plot(m.real, m.imag, "*", color=COL[c], ms=16, mec="k", label=f"mean g = {m.real:.3f}")
    txt.append(f"{CH[c]}: mean g {m.real:.3f}, mean |g|² {np.mean(np.abs(g) ** 2):.3f}, |mean g|² {abs(m) ** 2:.3f}")
a.plot(1, 0, "k+", ms=14, mew=2)
a.set_aspect("equal"); a.set_xlim(-0.4, 1.8); a.set_ylim(-1.1, 1.1)
a.set_xlabel("real part"); a.set_ylabel("imaginary part")
a.set_title("(a) round-0 D table after normalisation: feed-X gains\n(grey circle: |g| = 1; +: the identity)")
a.legend(fontsize=7.5, loc="upper left", framealpha=0.9)
fig.text(0.03, 0.02, "\n".join(txt) + "\nThe least-squares normalisation makes mean g ≈ mean |g|², not |mean g|² ≈ 1:\n"
       "a scatter in amplitude or phase leaves the typical |g| below 1.", fontsize=9, va="bottom")
a = ax[1]
bins = np.linspace(0, 1.8, 73)
for c in CHANS:
    for p, ls, nm in ((0, "-", "xx"), (1, "--", "yy")):
        v = np.abs(J0[c][:, :, p, p]).ravel(); v = v[np.isfinite(v)]
        a.hist(v, bins, histtype="step", color=COL[c], ls=ls, lw=1.6, label=f"{CH[c]} |g_{nm}|: median {np.median(v):.3f}")
v = np.abs(J0[77][:, :, 0, 0]); p5, p95 = np.nanpercentile(v, [5, 95])
a.axvspan(p5, p95, color=COL[77], alpha=0.08, label=f"98.56 MHz |g_xx|, 5–95 %: {p5:.2f}–{p95:.2f}")
a.axvline(1, color="k", lw=0.8)
a.set_xlabel("|g| after normalisation"); a.set_ylabel("tiles × fine channels")
a.set_title("(b) gain amplitudes after normalisation: below 1\nwherever the gains scatter")
a.legend(fontsize=8, loc="upper left")
a = ax[2]
bins = np.linspace(0.4, 3.0, 105)
for c in CHANS:
    for p, ls, nm in ((0, "-", "XX"), (1, "--", "YY")):
        a.hist(baseline_factors(J0[c], p), bins, histtype="step", color=COL[c], ls=ls, lw=1.6, density=True,
               label=f"{CH[c]} {nm}: median ×{flux_factor(J0[c], p):.2f}")
a.axvline(1, color="k", lw=0.8)
a.set_xlabel("1 / (|gᵢ| |gⱼ|): factor on the visibility of baseline i–j")
a.set_ylabel("fraction of baselines (density)")
a.set_title("(c) what applying the table does to each\nbaseline: the median factor is the flux change")
a.legend(fontsize=8)
fig.suptitle("B7.2. Why the normalisation makes the Sun brighter. Data: the round-0 polarisation table as kept by the pipeline "
             "(after the solve, the flagging and the normalisation).", fontsize=11)
fig.tight_layout(rect=(0, 0.17, 1, 0.96))
save(fig, "B7_2_normalisation.svg")

# ================================================================================ B7.3 the experiment, predicted from the table
fig, ax = plt.subplots(1, 2, figsize=(13, 4.6), gridspec_kw=dict(width_ratios=[1.3, 1]))
a = ax[0]
x = np.arange(4); wd = 0.38
lab, pa, km = [], [], []
for c in CHANS:
    for p, nm in ((0, "XX"), (1, "YY")):
        amp = np.abs(J0[c][:, :, p, p])
        lab.append(f"{CH[c]}\n{nm}")
        pa.append(flux_factor(J0[c], p))
        km.append(flux_factor(J0[c], p, amp / np.nanmedian(amp)))
b1 = a.bar(x - wd / 2, pa, wd, color=[COL[76], COL[76], COL[77], COL[77]], label="P-AIRCARS normalisation (as run)")
b2 = a.bar(x + wd / 2, km, wd, color="0.75", ec="k", label="experiment: then divide each feed by its median |g|")
for bb, v in list(zip(b1, pa)) + list(zip(b2, km)):
    a.text(bb.get_x() + bb.get_width() / 2, v + 0.01, f"×{v:.2f}", ha="center", fontsize=9)
a.axhline(1, color="k", lw=0.8)
a.set_xticks(x, lab); a.set_ylim(0.8, 1.32); a.set_ylabel("expected flux change when applied")
a.set_title("(a) expected flux change of polarisation round 0,\ncomputed from the table (median of 1/(|gᵢ||gⱼ|))")
a.legend(fontsize=8, loc="upper left")
a = ax[1]
a.axis("off")
a.text(0, 0.98,
       "What the notebook's experiment (B7.3) does:\n"
       "• take the same flagged round-0 table;\n"
       "• normalise it as P-AIRCARS does;\n"
       "• then divide the X and Y gains by their median\n   amplitude, as the intensity self-calibration does;\n"
       "• apply it and measure the flux on 10–100 m baselines.\n\n"
       "Left: the result expected from the table alone.\n"
       "If the normalisation causes the brightening, the grey\n"
       "bars stay at 1 and the coloured ones do not.\n\n"
       "Not confirmed: the apply itself has not been run on\n"
       "this Mac yet (the notebook stops before B7), so the\n"
       "measured visibility flux is not shown.", va="top", fontsize=10)
fig.suptitle("B7.3. The experiment: keep the median gain at 1 instead of the least-squares average "
             "(not part of P-AIRCARS; data: the pipeline's round-0 table).", fontsize=11)
fig.tight_layout()
save(fig, "B7_3_experiment.svg")

# ================================================================================ B7.4 rounds 0-7
fig, ax = plt.subplots(1, 3, figsize=(18, 5))
rr = np.arange(8)
for a in ax:
    a.axvspan(-0.5, 2.5, color="0.92"); a.axvspan(2.5, 7.5, color="#fff7e6")
    a.set_xticks(rr); a.set_xlabel("polarisation round"); a.set_xlim(-0.5, 7.5)
a = ax[0]
for c in CHANS:
    a.plot(rr, [FLUX[c][f"pol{r}"] / 1e3 for r in rr], "o-", color=COL[c], label=CH[c])
a.set_ylabel("Stokes I flux within 2 R☉ (kJy)")
a2 = a.twinx()
ratio = [FLUX[77][f"pol{r}"] / FLUX[76][f"pol{r}"] for r in rr]
a2.plot(rr, ratio, "ks--", label="98.56 / 97.28 MHz (right axis)")
for r in (0, 1, 7):
    a2.text(r + 0.15, ratio[r] - 0.035, f"{ratio[r]:.2f}", ha="left", fontsize=9)
a2.set_ylim(0.9, 1.45); a2.set_ylabel("ratio")
a.set_ylim(20, 40)
h1, l1 = a.get_legend_handles_labels(); h2, l2 = a2.get_legend_handles_labels()
a.legend(h1 + h2, l1 + l2, fontsize=8, loc="center right")
a.set_title("(a) flux of the image at the start of each round\n(round r images the data calibrated by rounds 0…r−1)")
a.text(1, 39.2, "one D per tile", ha="center", fontsize=9, va="top"); a.text(5, 39.2, "one D shared by all tiles", ha="center", fontsize=9, va="top")
a = ax[1]
for c in CHANS:
    lk = LK[c]
    for k, (nm, mk) in enumerate((("Q", "o-"), ("U", "s--"), ("V", "^:"))):
        a.plot(rr, [100 * lk[r][k] for r in rr], mk, color=COL[c], alpha=1 if k == 0 else 0.6,
               label=f"{CH[c]} {nm}/I" if c == 77 or k == 0 else f"{nm}/I")
a.axhline(0, color="k", lw=0.6)
a.set_ylabel("measured leakage on the disc (%)")
a.set_title("(b) leakage measured in each round (step 3)")
a.legend(fontsize=8, ncol=2, loc="lower right")
a = ax[2]
for c in CHANS:
    Js = [poldcal(c, r) for r in rr]
    a.plot(rr, [np.nanmedian(np.abs(J[:, :, 0, 0])) for J in Js], "o-", color=COL[c], label=f"{CH[c]} median |g_xx|")
    a.plot(rr, [np.nanmedian(np.abs(J[:, :, 1, 1])) for J in Js], "s--", color=COL[c], alpha=0.6, label="median |g_yy|")
a.axhline(1, color="k", lw=0.6)
a.set_ylabel("median gain amplitude in the kept table")
a.set_title("(c) the kept D table of each round (rounds 3–6: the\narray matrix alone; round 7: round-1 table × array matrix)")
a.legend(fontsize=8, loc="lower center")
fig.suptitle(f"B7.4. Polarisation rounds 0–7 from the pipeline's kept products (run {RUN}).", fontsize=11)
fig.tight_layout()
save(fig, "B7_4_rounds.svg")

# ================================================================================ B8.1 cut out the data
t = table(RAW, ack=False)
nt = t.nrows() // NBL
a1 = t.getcol("ANTENNA1", 0, NBL); a2_ = t.getcol("ANTENNA2", 0, NBL)
tt, amp, fl = [], [], []
for i in range(nt):
    r0 = i * NBL
    uvw = t.getcol("UVW", r0, NBL); b = np.hypot(uvw[:, 0], uvw[:, 1])
    m = (b > 10) & (b < 100)
    d = t.getcol("DATA", r0, NBL)[m]; f = t.getcol("FLAG", r0, NBL)[m]
    x = 0.5 * (d[..., 0] + d[..., 3]); x[f[..., 0] | f[..., 3]] = np.nan
    tt.append(t.getcol("TIME", r0, 1)[0]); amp.append(np.nanmean(np.abs(x))); fl.append(f.mean())
t.close()
tt = np.array(tt); amp = np.array(amp); fl = np.array(fl)
ff_ = table(RAW + "/FIELD", ack=False); pc = np.degrees(ff_.getcol("PHASE_DIR"))[0, 0]; ff_.close()
hsun = fits.getheader(final(77))
sun = np.array([hsun["CRVAL1"] % 360, hsun["CRVAL2"]])
t0 = Time("2015-12-04T03:50:05").mjd * 86400
t1 = Time("2015-12-04T03:54:47").mjd * 86400
sec = tt - t0
fig, ax = plt.subplots(1, 2, figsize=(17, 5), gridspec_kw=dict(width_ratios=[2.2, 1]))
a = ax[0]
ok = fl < 0.99
a.plot(sec[ok], amp[ok], ".", color="0.6", ms=3, label="raw MS: one point per 0.5 s step", rasterized=True)
a.plot(sec[~ok], np.full((~ok).sum(), np.nanmin(amp[ok]) * 0.98), "x", color="tab:red", ms=5,
       label="0.5 s steps flagged in the raw MS")
edges = np.arange(0, (t1 - t0) + 0.01, 2.0)
k = np.digitize(sec, edges) - 1
avg = np.array([np.nanmean(amp[(k == j) & ok]) if np.any((k == j) & ok) else np.nan for j in range(len(edges) - 1)])
a.step(edges[:-1], avg, where="post", color="k", lw=1.2, label=f"averaged to 2 s: {len(edges) - 1} time steps")
a.axvspan(sec[0] - 0.25, 0, color="tab:orange", alpha=0.25, label="left out (quack, B2.4)")
a.axvspan(t1 - t0, sec[-1] + 0.25, color="tab:orange", alpha=0.25)
a.axvspan(140.5, 150.5, color="tab:green", alpha=0.3, label="the 10 s of the final image (B8.4)")
a.axvline(240, color="tab:purple", ls="--"); a.text(237, np.nanmin(amp[ok]) + 2, "240 s: the longest piece\nP-AIRCARS allows; "
                                                        "282 s gives\nint(282/240) = 1 piece", fontsize=8.5, va="top", color="tab:purple")
a.set_xlabel("seconds after 03:50:05 UT"); a.set_ylabel("|(XX+YY)/2| on 10–100 m baselines (raw, uncalibrated)")
a.set_xlim(sec[0] - 2, sec[-1] + 2)
a.set_title("(a) the time axis: 03:50:05–03:54:47 UT kept and averaged to 2 s (coarse channels 76+77, all 16 fine channels)")
a.legend(fontsize=8, loc="lower left", ncol=2)
a = ax[1]
cosd = np.cos(np.radians(sun[1]))
dx = -((pc[0] % 360) - sun[0]) * cosd; dy = pc[1] - sun[1]          # degrees; east (RA up) to the left
a.add_patch(Circle((0, 0), RSUN / 3600, color="gold", alpha=0.7))
a.add_patch(Circle((0, 0), 2 * RSUN / 3600, fill=False, color="goldenrod", ls=":"))
a.plot(-dx, dy, "k+", ms=14, mew=2)
a.text(-dx, dy + 0.06, f"phase centre of the raw MS\nRA {pc[0] % 360:.3f}°, Dec {pc[1]:.3f}°", ha="center", fontsize=8.5)
a.plot(0, 0, "x", color="tab:red", ms=10, mew=2)
a.text(0, -0.36, f"the Sun: new phase centre\nRA {sun[0]:.3f}°, Dec {sun[1]:.3f}°", ha="center", fontsize=8.5, color="tab:red")
a.annotate("", (0, 0), (-dx, dy), arrowprops=dict(arrowstyle="-|>", color="tab:red", lw=1.5))
a.text(-dx / 2, 0.05, f"{np.hypot(dx, dy):.2f}°", ha="center", color="tab:red")
a.set_xlim(0.25 + max(0, -dx), min(0, -dx) - 0.35); a.set_ylim(-0.5, 0.5); a.set_aspect("equal")
a.set_xlabel("offset in RA from the Sun (deg; east to the left)"); a.set_ylabel("offset in Dec (deg)")
a.set_title("(b) the phase centre is moved to the Sun\n(gold: optical disc, dotted: 2 R☉)")
fig.suptitle("B8.1. Cut out the data for the final image. Data: the raw Sun MS (time grid, flags, phase centre) and the "
             "final image header (the Sun's position). Same 6 fine channels per coarse channel as before.", fontsize=11)
fig.tight_layout(rect=(0, 0, 1, 0.95))
save(fig, "B8_1_cut.svg")

# ================================================================================ B8.2 apply the calibration
fig = plt.figure(figsize=(18, 5.8))
gs = fig.add_gridspec(1, 3, width_ratios=[1.15, 1.3, 0.85], wspace=0.28, top=0.83, left=0.03, right=0.98)
a = fig.add_subplot(gs[0]); a.axis("off"); a.set_xlim(0, 1); a.set_ylim(0, 1)
box(a, 0.05, 0.80, 0.9, 0.13, "2 s target data, DATA column (B8.1)", fc="0.93")
box(a, 0.05, 0.57, 0.9, 0.15, "1. Cen A bandpass × attenuation factor + cross-hand phase\n(B3)  → split: DATA = Cen-A-calibrated", fc="#eef3fb")
box(a, 0.05, 0.34, 0.9, 0.15, "2. intensity self-cal round 9: gains G (per minute,\ninterpolated in time) + bandpass B (B5, B6) → CORRECTED", fc="#fff4e0")
box(a, 0.05, 0.11, 0.9, 0.15, "3. QuartiCal: final polarisation table D\n(round-1 per tile × round-7 array, B7) → CORRECTED", fc="#fde8e8")
for y0, y1 in ((0.80, 0.72), (0.57, 0.49), (0.34, 0.26)):
    arrow(a, 0.5, y0, 0.5, y1)
a.text(0.05, 0.02, "Schematic (no data). The order is the pipeline's.", fontsize=9)
a.set_title("(a) three tables, applied in turn", fontsize=10)
a = fig.add_subplot(gs[1])
g = table(f"{O}/caltables/selfcal_1133236216_ch_77.gcal", ack=False)
ga = g.getcol("ANTENNA1"); gt = g.getcol("TIME"); gc = g.getcol("CPARAM")[:, 0, 0]; gf = g.getcol("FLAG")[:, 0, 0]; g.close()
gc = gc.astype(complex); gc[gf] = np.nan
ts = np.arange(141) * 2.0 + 1.0 + 0.5      # 2 s step centres after 03:50:05 (first step starts 03:50:05.5; see snippets)
shown = 0
for ant in range(128):
    m = ga == ant
    if np.isnan(gc[m]).any() or shown >= 6:
        continue
    x = gt[m] - t0; y = np.abs(gc[m])
    ln, = a.plot(x, y, "o", ms=8)
    a.plot(ts, np.interp(ts, x, y), ".", color=ln.get_color(), ms=2.5, rasterized=True)
    shown += 1
a.axvspan(140.5, 150.5, color="tab:green", alpha=0.3, label="the 10 s of the final image")
a.plot([], [], "ko", ms=8, label="solution at a snapshot (one per minute)")
a.plot([], [], "k.", ms=3, label="value used at each 2 s step (straight line\nbetween snapshots; ends: held constant)")
a.set_xlabel("seconds after 03:50:05 UT"); a.set_ylabel("|G|, feed X"); a.set_ylim(0.7, 2.5)
a.set_title("(b) step 2: intensity gains of 6 tiles at 98.56 MHz, and how they are\nspread over the 2 s steps (linear interpolation)", fontsize=10)
a.legend(fontsize=8, loc="upper left")
a = fig.add_subplot(gs[2])
x = np.arange(2)
for i, c in enumerate(CHANS):
    v = [flux_factor(JF[c], 0), flux_factor(JF[c], 1)]
    bb = a.bar(x + (i - 0.5) * 0.38, v, 0.38, color=COL[c], label=CH[c])
    for b_, vv in zip(bb, v):
        a.text(b_.get_x() + b_.get_width() / 2, vv + 0.01, f"×{vv:.2f}", ha="center", fontsize=9)
a.axhline(1, color="k", lw=0.8)
a.set_xticks(x, ["XX", "YY"]); a.set_ylim(0.8, 1.45)
a.set_ylabel("expected flux change: median 1/(|gᵢ||gⱼ|)")
a.set_title("(c) step 3: what the final D table\ndoes to the flux", fontsize=10)
a.legend(fontsize=8, loc="upper left")
fig.suptitle("B8.2. Apply the calibration to the 2 s target data. Data: the final tables in out/…/caltables (gcal, dcal).",
             fontsize=11)
save(fig, "B8_2_apply.svg")

# ================================================================================ B8.3 flags
MSF = f"{O}/ms_flags/target_1133236216_ch_{{c}}_t_20151204035005_20151204035447.ms.flagversions"
tn = table(RAW + "/ANTENNA", ack=False); names = list(tn.getcol("NAME")); tn.close()
bad_idx = [names.index(n) for n in BAD]
fig, ax = plt.subplots(1, 3, figsize=(18, 5), gridspec_kw=dict(width_ratios=[1.5, 1, 1]))
res = {}
for c in CHANS:
    res[c] = {}
    for v in ("uvflag_1", "finalflag_1"):
        tf = table(f"{MSF.format(c=c)}/flags.{v}", ack=False); F = tf.getcol("FLAG"); tf.close()
        res[c][v] = F
F = res[77]["uvflag_1"]
Fr = F.reshape(-1, NBL, F.shape[1], F.shape[2])
per_row = Fr.mean(axis=(0, 2, 3))
asA1 = np.array([per_row[(a1 == i) & (a2_ != i)].mean() if np.any((a1 == i) & (a2_ != i)) else np.nan for i in range(128)])
asA2 = np.array([per_row[(a2_ == i) & (a1 != i)].mean() if np.any((a2_ == i) & (a1 != i)) else np.nan for i in range(128)])
a = ax[0]
xx_ = np.arange(128)
a.bar(xx_ - 0.2, asA1, 0.4, color="tab:red", label="baselines where the tile is ANTENNA1")
a.bar(xx_ + 0.2, asA2, 0.4, color="tab:blue", label="baselines where the tile is ANTENNA2")
for i in bad_idx:
    a.text(i, 1.03, names[i][4:], rotation=90, ha="center", va="bottom", fontsize=7.5, color="tab:red")
t15 = names.index("Tile015")
a.annotate("Tile015: all-zero data in the raw MS\n→ flagged by the zero clip", (t15, 1.0), (14, 1.25), fontsize=8.5,
           arrowprops=dict(arrowstyle="->"))
a.set_ylim(0, 1.45); a.set_xlim(-1, 128)
a.set_xlabel("tile index"); a.set_ylabel("fraction flagged (98.56 MHz)")
a.set_title("(a) steps 1 and 3, per tile: the 10 broken tiles (red labels) are flagged only\nas ANTENNA1, "
            "so tiles with a low index lose more of their baselines", fontsize=10)
a.legend(fontsize=8, loc="upper right")
a = ax[1]
per_t = Fr[:, a1 != a2_].mean(axis=(1, 2, 3))
tsec = np.arange(len(per_t)) * 2.0
a.plot(tsec, per_t, "k.-", ms=4)
full = per_t > 0.99
a.plot(tsec[full], per_t[full], "s", color="tab:orange", ms=8,
       label=f"fully flagged: {full[:10].sum()} steps ({2 * full[:10].sum()} s) at the start,\n{full[-10:].sum()} steps ({2 * full[-10:].sum()} s) at the end "
             "(quack interval 4 s)")
a.text(140, 0.12, f"elsewhere {100 * np.median(per_t):.1f} %: the broken tiles\nand Tile015 (panel a)", ha="center", fontsize=9)
print("per-step flag fraction, first 4 / last 4:", per_t[:4].round(3), per_t[-4:].round(3))
a.set_xlabel("seconds after the first 2 s step"); a.set_ylabel("fraction of cross-correlations flagged")
a.set_title("(b) step 2, per 2 s step", fontsize=10)
a.legend(fontsize=8, loc="center"); a.set_ylim(0, 1.05)
a = ax[2]
for c in CHANS:
    for v, ls, nm in (("uvflag_1", "--", "after steps 1–3"), ("finalflag_1", "-", "final (after the uv flagger)")):
        Fx = res[c][v].reshape(-1, NBL, res[c][v].shape[1], 4)[:, a1 != a2_]
        a.plot(np.arange(Fx.shape[2]) + 1, 100 * Fx.mean(axis=(0, 1, 3)), "o" + ls, color=COL[c],
               label=f"{CH[c]}, {nm}: {100 * Fx.mean():.1f} %")
a.set_xlabel("fine channel (6 per coarse channel)"); a.set_ylabel("cross-correlations flagged (%)")
add = {c: 100 * (res[c]["finalflag_1"].reshape(-1, NBL, 6, 4)[:, a1 != a2_].mean() - res[c]["uvflag_1"].reshape(-1, NBL, 6, 4)[:, a1 != a2_].mean()) for c in CHANS}
a.set_title(f"(c) step 4, per fine channel: the uv-plane flagger\nadds {add[76]:.1f} % (97.28 MHz) and {add[77]:.1f} % (98.56 MHz)", fontsize=10)
a.legend(fontsize=8)
fig.suptitle("B8.3. Flag the corrected 2 s data. Data: the flag versions the pipeline saved (out/…/ms_flags): "
             "'uvflag_1' just before the uv-plane flagger, 'finalflag_1' at the end of the run.", fontsize=11)
fig.tight_layout()
save(fig, "B8_3_flag.svg")
FLAGPCT = {c: {v: 100 * res[c][v].reshape(-1, NBL, res[c][v].shape[1], 4)[:, a1 != a2_].mean() for v in res[c]} for c in CHANS}
del res, F, Fr

# ================================================================================ B8.4 the image
fig = plt.figure(figsize=(18, 8.6))
gs = fig.add_gridspec(2, 4, wspace=0.42, hspace=0.38)
st77, st76 = stats(final(77)), stats(final(76))
show(fig.add_subplot(gs[0, 0]), final(77), 0, f"98.56 MHz, Stokes I\npeak {st77['peak']:.0f} Jy/beam ({st77['tb']:.2f} MK), "
     f"{st77['flux'] / 1e3:.1f} kJy", cmap="inferno", vmin=0, vmax=900)
for j, (s, nm) in enumerate(((1, "Q"), (2, "U"), (3, "V"))):
    show(fig.add_subplot(gs[0, j + 1]), final(77), s, f"98.56 MHz, Stokes {nm}", cmap="coolwarm", vmin=-30, vmax=30, ylab=False)
show(fig.add_subplot(gs[1, 0]), final(76), 0, f"97.28 MHz, Stokes I\npeak {st76['peak']:.0f} Jy/beam ({st76['tb']:.2f} MK), "
     f"{st76['flux'] / 1e3:.1f} kJy", cmap="inferno", vmin=0, vmax=900)
show(fig.add_subplot(gs[1, 1]), final(77, "models"), 0, "98.56 MHz, clean model I\n(blobs of 0, 4, 7 pixels)",
     cmap="inferno", vmin=0, vmax=np.nanpercentile(plane(final(77, "models")), 99.9), label="Jy/pixel", ylab=False)
show(fig.add_subplot(gs[1, 2]), final(77, "residuals"), 0, "98.56 MHz, residual I\n(what clean left)", cmap="coolwarm",
     vmin=-30, vmax=30, ylab=False)
a = fig.add_subplot(gs[1, 3])
cmd = [l for l in open(f"{W}/logs/imaging_1133236216_ch_77.log") if "INFO - wsclean" in l][0].split()
arg = lambda f: cmd[cmd.index(f) + 1]
lo, hi, tk = float(arg("-minuv-l")), float(arg("-maxuv-l")), float(arg("-taper-tukey"))
u = np.linspace(0, 1100, 1000)
wgt = np.where(u < lo, 0, np.where(u > hi, 0, np.where(u < hi - tk, 1, 0.5 * (1 + np.cos(np.pi * (u - (hi - tk)) / tk)))))
a.plot(u, wgt, "k")
a.fill_between(u, wgt, color="0.85")
a.text(hi - tk - 20, 0.5, f"Tukey taper:\n{tk:.0f} λ wide", ha="right", fontsize=9)
a.text(lo + 20, 1.06, f"{lo:.0f}–{hi:.0f} λ used", fontsize=9)
a.set_ylim(0, 1.2); a.set_xlabel("baseline length (wavelengths)"); a.set_ylabel("extra weight factor")
a.set_title("baseline weighting on top of Briggs 0\n(schematic of the wsclean settings, 98.56 MHz)", fontsize=10)
fig.suptitle(f"B8.4. The final 10 s images (wsclean, pipeline products in out/…/imagedir_*: images, models, residuals). "
             f"98.56 MHz: {arg('-size')} × {arg('-size')} pixels of {arg('-scale')}, -interval {arg('-interval')} {cmd[cmd.index('-interval') + 2]}, "
             "Briggs 0, multiscale clean.\nBefore primary-beam correction. Axes: solar radii from the phase centre "
             "(the Sun), RA increasing to the left. Dotted: optical disc. T_B: Rayleigh–Jeans over the restoring beam.",
             fontsize=10.5)
save(fig, "B8_4_image.svg")

# ================================================================================ B8.5 primary-beam correction
fig, ax = plt.subplots(1, 3, figsize=(17, 5.2), gridspec_kw=dict(width_ratios=[1, 1, 1.1]))
BEAM, SHIFT = {}, {}
for i, c in enumerate(CHANS):
    I0, I1 = plane(final(c)), plane(final(c, "pbcor_images"))
    m = I0 > 0.1 * np.nanmax(I0)
    # the pbcor image is offset by whole pixels from the image although the headers agree: find the offset
    best = min(((np.nanstd(I0[m] / np.roll(I1, (dy, dx), (0, 1))[m]), dy, dx) for dy in range(-3, 4) for dx in range(-3, 4)))
    SHIFT[c] = best[1:]
    with np.errstate(divide="ignore", invalid="ignore"):
        bm = I0 / np.roll(I1, SHIFT[c], (0, 1))
    bm[~m] = np.nan
    e = extent(final(c))
    a = ax[i]
    im = a.imshow(bm, origin="lower", extent=e, cmap="viridis", vmin=0.945, vmax=0.97)
    a.add_patch(Circle((0, 0), 1, fill=False, color="k", lw=0.8, ls=":"))
    a.set_xlim(-2, 2); a.set_ylim(-2, 2)
    BEAM[c] = (np.nanmedian(bm), np.nanpercentile(bm, 1), np.nanpercentile(bm, 99))
    plt.colorbar(im, ax=a, fraction=0.046, pad=0.03, label="image / beam-corrected image")
    a.set_title(f"{CH[c]}: beam gain where I > 10 % of the peak\nmedian {BEAM[c][0]:.3f} (1–99 %: {BEAM[c][1]:.3f}–{BEAM[c][2]:.3f})",
                fontsize=10)
    a.text(0.02, 0.02, f"the beam-corrected image lies {-SHIFT[c][0]} pixel higher\nand {-SHIFT[c][1]} pixel(s) to the right; shifted back here",
           transform=a.transAxes, fontsize=8, bbox=dict(fc="w", alpha=0.8))
    a.set_xlabel("x (R☉)"); a.set_ylabel("y (R☉)")
a = ax[2]
x = np.arange(2)
for i, c in enumerate(CHANS):
    v = [FLUX[c]["final"] / 1e3, FLUX[c]["pbcor"] / 1e3]
    bb = a.bar(x + (i - 0.5) * 0.38, v, 0.38, color=COL[c], label=CH[c])
    for b_, vv in zip(bb, v):
        a.text(b_.get_x() + b_.get_width() / 2, vv + 0.3, f"{vv:.1f}", ha="center", fontsize=9)
a.set_xticks(x, ["before beam correction", "after"]); a.set_ylabel("Stokes I flux within 2 R☉ (kJy)")
r0_, r1_ = FLUX[77]["final"] / FLUX[76]["final"], FLUX[77]["pbcor"] / FLUX[76]["pbcor"]
a.set_title(f"flux: both rise by ~4 %; ratio 98.56/97.28\n{r0_:.3f} before, {r1_:.3f} after", fontsize=10)
a.set_ylim(0, 42); a.legend(fontsize=8, loc="upper left")
fig.suptitle("B8.5. Primary-beam correction (FEE beam, full Jones per pixel). Data: the pipeline's final images before "
             "and after the correction (out/…/images and pbcor_images).", fontsize=11)
fig.tight_layout()
save(fig, "B8_5_pbcor.svg")

# ================================================================================ B8.6 solar coordinates
import sunpy.coordinates.sun as ssun
hh = fits.getheader(glob.glob(f"{IMD}/final_hpcs/*98.56*")[0])
pang = ssun.P(hh["DATE-OBS"]).deg
fig, ax = plt.subplots(1, 2, figsize=(13, 6))
a = ax[0]
fn = final(77, "pbcor_images")
e = np.array(extent(fn, unit=1))
a.imshow(plane(fn), origin="lower", extent=e, cmap="inferno", vmin=0, vmax=950)
a.set_xlim(-2600, 2600); a.set_ylim(-2600, 2600)   # pixel x grows to the west: east is on the left, as on the sky
a.set_xlabel("offset from the Sun along RA (arcsec, east to the left)"); a.set_ylabel("offset along Dec (arcsec, celestial north up)")
L = 1600
sx, sy = -L * np.sin(np.radians(pang)), L * np.cos(np.radians(pang))     # solar north: P degrees east of celestial north
a.annotate("", (sx, sy), (0, 0), arrowprops=dict(arrowstyle="-|>", color="c", lw=2))
a.text(sx - 150, sy + 150, f"solar north\n(P = {pang:+.1f}°)", color="c", fontsize=9, ha="center")
a.annotate("", (0, L), (0, 0), arrowprops=dict(arrowstyle="-|>", color="w", lw=1.2, ls="--"))
a.text(250, L + 150, "celestial north", color="w", fontsize=9, ha="left")
a.add_patch(Circle((0, 0), RSUN, fill=False, color="w", ls=":"))
a.set_title("(a) beam-corrected image, sky coordinates (RA, Dec)\n98.56 MHz", fontsize=10)
a = ax[1]
fh = glob.glob(f"{IMD}/final_hpcs/*98.56*")[0]
e = np.array(extent(fh, unit=1)) + np.array([hh["CRVAL1"]] * 2 + [hh["CRVAL2"]] * 2)
a.imshow(plane(fh), origin="lower", extent=e, cmap="inferno", vmin=0, vmax=950)
a.add_patch(Circle((0, 0), hh["RSUN_OBS"], fill=False, color="w", ls=":"))
for lat in np.radians(np.arange(-60, 61, 30)):                    # rough grid of solar latitude lines
    lon = np.radians(np.linspace(-90, 90, 50))
    B0 = np.radians(hh["HGLT_OBS"])
    y = hh["RSUN_OBS"] * (np.sin(lat) * np.cos(B0) - np.cos(lat) * np.cos(lon) * np.sin(B0))
    x = hh["RSUN_OBS"] * np.cos(lat) * np.sin(lon)
    a.plot(x, y, color="c", lw=0.8, alpha=0.8, ls="--")
a.annotate("", (0, 1600), (0, 0), arrowprops=dict(arrowstyle="-|>", color="c", lw=2))
a.text(0, 1720, "solar north", color="c", fontsize=9, ha="center")
a.set_xlim(-2600, 2600); a.set_ylim(-2600, 2600)
a.set_xlabel("solar X (arcsec, helioprojective)"); a.set_ylabel("solar Y (arcsec)")
a.set_title(f"(b) the same image as *_HPC.fits: rotated by P, solar north up\n(dotted: limb, R☉ = {hh['RSUN_OBS']:.0f}″ "
            f"as seen from the MWA; lines: latitude ±30°, ±60°)", fontsize=10)
fig.suptitle(f"B8.6. Solar coordinates. Data: the pipeline's pbcor image and its *_HPC.fits; P angle {pang:.1f}° at "
             f"{hh['DATE-OBS']} UT (sunpy). Both in Jy/beam.", fontsize=11)
fig.tight_layout()
save(fig, "B8_6_hpc.svg")

# ================================================================================ B9 the two frequencies
def frame(path, t="2015-12-04T03:52:26.5"):
    z = np.load(path); nu = float(z["freq_mhz"]) * 1e6; ex = z["extent"]
    i = list(z["times"]).index(t)
    d = z["data"][i, 0].astype(float); n = d.shape[0]; pix = (ex[1] - ex[0]) / n
    xg = np.linspace(ex[0] + pix / 2, ex[1] - pix / 2, n); X, Y = np.meshgrid(xg, xg)
    bmaj, bmin, _ = z["beams"][i]
    return float(path.stem.split('_')[1]), np.nansum(d[np.hypot(X, Y) < 2 * RSUN]) / (np.pi * bmaj * bmin / (4 * np.log(2)) / pix ** 2)


Q24 = REPO_ROOT / "data/quiet2015"
pol24 = dict(frame(p) for p in (Q24 / "dec4_aia24").glob("dec4_*.npz"))
nop24 = dict(frame(p) for p in (Q24 / "dec4_aia24_nopol").glob("dec4_*.npz"))
kf24 = dict(frame(p) for p in (Q24 / "dec4_kf").glob("dec4_*.npz"))   # whole-scan rerun, Cen A flags kept
steps = [("int0", "intensity self-cal,\nround 0 image (Cen A tables)"), ("int9", "intensity self-cal,\nround 9 image"),
         ("pol0", "polarisation self-cal,\nround 0 image"), ("pol1", "polarisation,\nround 1 image"),
         ("pol7", "polarisation,\nround 7 image"), ("final", "final 10 s image"), ("pbcor", "final 10 s,\nbeam-corrected")]
fig, ax = plt.subplots(1, 2, figsize=(18, 5.6), gridspec_kw=dict(width_ratios=[1.35, 1]))
a = ax[0]
x = np.arange(len(steps))
for c in CHANS:
    a.plot(x, [FLUX[c][k] / 1e3 for k, _ in steps], "o-", color=COL[c], label=f"{CH[c]} (left axis)")
a.set_ylabel("Stokes I flux within 2 R☉ (kJy)"); a.set_ylim(20, 40)
a.set_xticks(x, [s for _, s in steps], fontsize=8.5)
a.axvspan(1.5, 4.5, color="#fff7e6")
a2 = a.twinx()
rat = [FLUX[77][k] / FLUX[76][k] for k, _ in steps]
a2.plot(x, rat, "ks--", label="ratio 98.56 / 97.28 (right axis)")
for xi, rv in zip(x, rat):
    a2.text(xi + 0.08, rv - 0.045, f"{rv:.2f}", ha="left", fontsize=9)
a2.set_ylim(0.8, 1.6); a2.set_ylabel("ratio")
h1, l1 = a.get_legend_handles_labels(); h2, l2 = a2.get_legend_handles_labels()
a.legend(h1 + h2, l1 + l2, fontsize=8, loc="upper left")
a.set_title(f"(a) the kept run {RUN} (coarse channels 76–77 only)\n"
            "(shaded: polarisation self-calibration)", fontsize=10)
a = ax[1]
fq = sorted(pol24)
a.plot(fq, [pol24[f] / nop24[f] for f in fq], "o-", color="#ff7f0e", ms=4, label="Cen A flags cleared")
a.plot(fq, [kf24[f] / nop24[f] for f in fq], "o-", color="#2ca02c", ms=4, label="Cen A flags kept")
for f in (98.56,):
    a.text(f + 3, pol24[f] / nop24[f], f"{f:.2f} MHz: ×{pol24[f] / nop24[f]:.2f}", fontsize=8.5, va="center", color="#ff7f0e")
    a.text(f - 2, kf24[f] / nop24[f] + 0.06, f"{f:.2f} MHz: ×{kf24[f] / nop24[f]:.2f}", fontsize=8.5, va="center", ha="right", color="#2ca02c")
a.legend(fontsize=8.5, loc="upper right")
a.axhline(1, color="0.5", lw=0.8)
a.set_xlabel("frequency (MHz)"); a.set_ylabel("flux with / without polarisation self-cal")
a.set_title("(b) 24 coarse channels, final 10 s image at 03:52:26.5 UT:\nflux with the polarisation self-calibration "
            "over flux without it", fontsize=10)
fig.suptitle("B9. The two frequencies through the pipeline. (a) Data: the kept run's images (work/…/selfcal_int, selfcal_pol; "
             "out/…/images, pbcor_images). (b) Data: data/quiet2015/dec4_aia24, dec4_kf and dec4_aia24_nopol.", fontsize=11)
fig.tight_layout()
save(fig, "B9_two_frequencies.svg")

# ================================================================================ numbers for the captions
print("\nflux (kJy):")
for k, _ in steps + [("pol2", ""), ("pol3", "")]:
    print(f"  {k:6s} {FLUX[76][k] / 1e3:7.2f} {FLUX[77][k] / 1e3:7.2f} ratio {FLUX[77][k] / FLUX[76][k]:.3f}")
print("final T_B MK:", {c: round(stats(final(c))["tb"], 3) for c in CHANS}, "pbcor:", {c: round(stats(final(c, 'pbcor_images'))["tb"], 3) for c in CHANS})
print("beam:", BEAM, "pbcor offset (dy, dx) to apply with np.roll:", SHIFT)
print("flags %:", FLAGPCT)
print("final D flux factor:", {c: (round(flux_factor(JF[c], 0), 3), round(flux_factor(JF[c], 1), 3)) for c in CHANS})
print("experiment:", dict(zip(lab, zip(np.round(pa, 3), np.round(km, 3)))))
print("24ch 97.28/98.56 pol, kf, nopol:", pol24[97.28], pol24[98.56], kf24[97.28], kf24[98.56], nop24[97.28], nop24[98.56])
print("24ch kf/nopol:", {f: round(kf24[f] / nop24[f], 3) for f in sorted(kf24)})
print("P angle", pang, "phase-centre shift deg", np.hypot(dx, dy))
