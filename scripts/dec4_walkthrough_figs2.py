#!/usr/bin/env python3
"""More Part A illustrations for docs/paircars-walkthrough-dec4.md, from the 4 Dec 2015 data and the kept run:
A6 time line of the two observations, A7b intensity self-calibration round by round, A7c the QuartiCal
Jones matrices. Reads P-AIRCARS-data/walkthrough/paircars (override with PAIRCARS_P)."""
import glob
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as _plt
_plt.rcParams["svg.fonttype"] = "none"   # real text in the SVG: sharp when zoomed
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import zarr
from astropy.io import fits
from astropy.time import Time
from casacore.tables import table

from solarburst.config import REPO_ROOT

P = os.environ.get("PAIRCARS_P", str(REPO_ROOT.parent / "P-AIRCARS-data/walkthrough/paircars"))
# Pipeline run the figures are made from (WT_RUN): the fixed P-AIRCARS run that keeps the Cen A flags.
# The original run with the flags lost is 1133236216_ch76-77_keep.
RUN = os.environ.get("WT_RUN", "1133236216_ch76-77_cenaflag")
W = glob.glob(f"{P}/work/{RUN}/20151204/*_target")[0]
OUT = f"{P}/out/{RUN}/20151204"
FIG = REPO_ROOT / "figures/quiet2015/dec4_walkthrough"


def save(fig, name):
    fig.savefig(FIG / name, dpi=150)
    plt.close(fig)
    print(FIG / name)


def ut(s):
    return Time(f"2015-12-04 {s}").datetime


def mjds(t):
    return Time(np.asarray(t) / 86400, format="mjd").datetime


# A6: time line ---------------------------------------------------------------------------------
z = np.load(REPO_ROOT / "data/quiet2015/dec4_walkthrough/dynspec_76-77.npz")
g = table(f"{OUT}/1133236216_target/caltables/selfcal_1133236216_ch_76.gcal", ack=False)
snaps = sorted(set(np.round(g.getcol("TIME"), 1))); g.close()
fig, ax = plt.subplots(2, 1, figsize=(14, 6), sharex=True, constrained_layout=True, gridspec_kw={"height_ratios": [1, 1.6]})
a = ax[0]
a.barh(1, ut("03:54:55") - ut("03:49:59"), left=ut("03:49:59"), height=0.5, color="tab:orange")
a.text(ut("03:52:27"), 1.42, "Sun, obsid 1133236216: 03:49:59 – 03:54:55 UT (296 s)", ha="center")
a.barh(0, ut("03:57:51") - ut("03:55:59"), left=ut("03:55:59"), height=0.5, color="tab:purple")
a.text(ut("03:56:55"), 0.42, "Cen A, obsid 1133236576:\n03:55:59 – 03:57:51 UT (112 s)", ha="center", va="bottom")
a.barh(0, ut("03:57:11") - ut("03:56:39"), left=ut("03:56:39"), height=0.5, color="k", alpha=0.5)
a.annotate("32 s used for the Cen A\ncalibration (B3.1)", (ut("03:56:55"), -0.2), (ut("03:55:00"), -0.55), arrowprops=dict(arrowstyle="->"), fontsize=9)
for t in mjds(snaps):
    a.plot([t, t], [0.72, 1.28], color="k", lw=2)
a.annotate("5 snapshots used for self-calibration (B4.1)", (mjds(snaps)[0], 1.25), (ut("03:49:20"), 1.95), arrowprops=dict(arrowstyle="->"), fontsize=9)
a.axvspan(ut("03:52:21.5"), ut("03:52:31.5"), color="tab:red", alpha=0.4)
a.annotate("10 s of the final image (B8)", (ut("03:52:26.5"), 0.75), (ut("03:53:10"), -0.55), arrowprops=dict(arrowstyle="->"), fontsize=9, color="tab:red")
a.set_ylim(-0.8, 2.2); a.set_yticks([])
a.set_title("A6. The two observations of 4 December 2015 and which parts of them P-AIRCARS uses")
b = ax[1]
st, ct = mjds(z["sun_t"]), mjds(z["cena_t"])
b.plot(st, np.median(np.nan_to_num(z["sun_amp"][:, [1, 2, 3, 4, 5, 6, 9, 10, 11, 12, 13, 14]]), 1), ".", ms=2, color="tab:orange", label="Sun")
b.plot(ct, np.nanmedian(z["cena_amp"][:, [1, 2, 3, 4, 5, 6, 9, 10, 11, 12, 13, 14]], 1), "o", ms=3, color="tab:purple", label="Cen A")
b.set_yscale("log"); b.set_ylabel("raw amplitude, median over\nbaselines and channels")
b.set_title("Raw signal (correlator units) through both observations: one point per time step.\nThe two levels cannot be compared directly: the Sun was recorded with 13 dB (×20) more receiver attenuation than Cen A (A8)")
b.legend(); b.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M")); b.xaxis.set_major_locator(mdates.MinuteLocator())
b.set_xlabel("UT, 4 December 2015")
save(fig, "A6_timeline.svg")

# A7b: intensity self-calibration round by round -------------------------------------------------
pre = glob.glob(f"{W}/*ch_76*selfcal_int/intselfcal_*_selfcal_0_I_image.fits")[0].replace("_0_I_image.fits", "")
rounds = sorted(int(f.split("_selfcal_")[-1].split("_")[0]) for f in glob.glob(pre + "_*_I_image.fits"))
show = [rounds[0], rounds[1], rounds[len(rounds) // 2], rounds[-1]]
fig, ax = plt.subplots(3, len(show) + 1, figsize=(21, 12), constrained_layout=True,
                       gridspec_kw={"width_ratios": [1] * len(show) + [1.2]})
half = 45
stats = []
for r in rounds:
    im = fits.getdata(f"{pre}_{r}_I_image.fits")[0, 0]
    res = fits.getdata(f"{pre}_{r}_I_residual.fits")[0, 0]
    n = im.shape[0]
    edge = np.r_[res[:40].ravel(), res[-40:].ravel()]
    stats.append((r, np.nanmax(im), np.nanstd(edge), np.nanmax(im) / np.nanstd(edge)))
for j, r in enumerate(show):
    h = fits.getheader(f"{pre}_{r}_I_image.fits"); pix = abs(h["CDELT1"]) * 60
    for i, kind in enumerate(("image", "model", "residual")):
        d = fits.getdata(f"{pre}_{r}_I_{kind}.fits")[0, 0]
        n = d.shape[0]; c = n // 2
        d = d[c - half:c + half, c - half:c + half]
        ext = [-half * pix, half * pix, -half * pix, half * pix]
        a = ax[i, j]
        if kind == "residual":
            v = np.nanpercentile(abs(d), 99.5); im_ = a.imshow(d, origin="lower", extent=ext, cmap="RdBu_r", vmin=-v, vmax=v)
        else:
            im_ = a.imshow(d, origin="lower", extent=ext, cmap="inferno", vmin=0 if kind == "image" else None,
                           vmax=None if kind == "image" else np.nanpercentile(d, 99.9))
        fig.colorbar(im_, ax=a, shrink=0.8)
        a.add_patch(plt.Circle((0, 0), 16, fill=False, color="c", lw=0.8, ls="--"))
        if i == 0:
            a.set_title(f"round {r}")
        if j == 0:
            a.set_ylabel({"image": "image (Jy/beam)", "model": "clean model (Jy/pixel)\n= the sky model of the next round",
                          "residual": "residual (Jy/beam)"}[kind])
s = np.array(stats)
gs = ax[0, -1].get_gridspec()
for a in ax[:, -1]:
    a.remove()
a = fig.add_subplot(gs[:, -1])
a.plot(s[:, 0], s[:, 3], "o-", color="k")
a.set_xlabel("self-calibration round"); a.set_ylabel("dynamic range = peak / noise far from the Sun")
a.set_title("The image improves round by round"); a.grid(alpha=0.3)
fig.suptitle("A7b. Intensity self-calibration of the Sun, coarse channel 76 (B5). Each round: image → clean model → solve the gains against "
             "that model → apply → image again.\nRound 0 is calibrated with the Cen A tables only. Dashed: optical Sun.")
save(fig, "A7b_selfcal_rounds.svg")
print("rounds", [(int(r), round(dr)) for r, _, _, dr in stats])

# A7c: the QuartiCal Jones matrices --------------------------------------------------------------
D = glob.glob(f"{W}/*ch_77*selfcal_pol/*selfcal_1.dcal")[0]
grp = zarr.open_group(D + "/D/D_0", mode="r")
gains = np.asarray(grp["gains"][:])[0, :, :, 0, :]          # (freq, antenna, corr)
flags = np.asarray(grp["gain_flags"][:])[0, :, :, 0].astype(bool)
gains[flags] = np.nan
freq = np.asarray(grp["gain_freq"][:]) / 1e6
fig, ax = plt.subplots(1, 4, figsize=(20, 4.8), constrained_layout=True)
names = ["XX: gain of feed X", "XY: how much of Y leaks into X", "YX: how much of X leaks into Y", "YY: gain of feed Y"]
for k, (a, nm) in enumerate(zip(ax, names)):
    d = np.abs(gains[:, :, k]).T
    cm = plt.get_cmap("viridis").copy(); cm.set_bad("0.85")
    im_ = a.imshow(d, aspect="auto", origin="lower", interpolation="nearest", cmap=cm, vmin=0, vmax=1.5 if k in (0, 3) else 0.15,
                   extent=[freq[0] - 0.08, freq[-1] + 0.08, -0.5, d.shape[0] - 0.5])
    fig.colorbar(im_, ax=a)
    a.set_title(nm); a.set_xlabel("frequency (MHz)")
    med = np.nanmedian(d)
    a.text(0.02, 0.97, f"median {med:.3f}", transform=a.transAxes, va="top", color="w", bbox=dict(fc="k", alpha=0.5))
ax[0].set_ylabel("tile index")
fig.suptitle("A7c. What QuartiCal solves: one 2 × 2 complex Jones matrix per tile and fine channel (polarisation self-calibration, round 1, "
             "coarse channel 77, B7).\nShown: the amplitude of each of the four elements. Diagonal: the feed gains. Off-diagonal: the leakage "
             "between the feeds (note the 10× smaller colour scale). Grey: flagged.")
save(fig, "A7c_quartical_jones.svg")
