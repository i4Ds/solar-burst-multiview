#!/usr/bin/env python3
"""Figures for sections B4.1-B6 of docs/paircars-walkthrough-dec4.md (P-AIRCARS self-calibration of the Sun,
4 Dec 2015, coarse channels 76/77 = 97.28 / 98.56 MHz).

Makes, in figures/quiet2015/dec4_walkthrough/ (SVG, text kept as text):
  B4_1_snapshots.svg   the five 0.5 s snapshots on the Sun's light curve, and the move of the phase centre
  B4_2_apply_cenA.svg  Sun visibilities before and after the Cen A tables (counts -> Jy)
  B5_1_imaging.svg     the uv range used for solving and imaging, the image grid, PSF and multiscale sizes
  B5_2_start_model.svg the Gaussian starting model against the data, and the 50' clean mask
  B5_3_one_round.svg   schematic of one round, plus what steps 4 and 8 do on our data
  B5_4_schedule.svg    the schedule the pipeline logged, with dynamic range and flux per round
  B6_bandpass_selfcal.svg  the bandpass solved on the Sun, rounds 4-9, and its effect per fine channel

Reads only (override the root with PAIRCARS_P):
  $P/data/1133236216_ch76-77/1133236216_ch76-77.ms (FIELD only) and 1133236216.metafits
  $P/work/<RUN>/20151204/*_target/
      selfcal_1133236216_ch_{76,77}_t_..._.ms                (5 snapshots: DATA raw, CORRECTED = after Cen A)
      selfcal_..._selfcal_int/intselfcal_*.ms.round{1..9}     (MS copies; .roundN = state after round N-1)
      selfcal_..._selfcal_int/*_selfcal_{r}.gcal / .bcal / _I_image.fits / _I_residual.fits / solar-mask.fits
      logs/selfcal_1133236216_ch_{76,77}_int.log              (schedule, wsclean commands, dynamic ranges)
  $P/out/<RUN>/20151204/calibrators/caltables/calibrator_1133236576_ch_{76,77}.bcal.att14.0
  data/quiet2015/dec4_walkthrough/dynspec_76-77.npz           (Sun light curve, made by an earlier script)
"""
import glob
import os
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Ellipse, FancyBboxPatch, Rectangle
import numpy as np
from astropy.coordinates import get_sun
from astropy.io import fits
from astropy.time import Time
from casacore.tables import table

from solarburst.config import REPO_ROOT

plt.rcParams["svg.fonttype"] = "none"
plt.rcParams["font.size"] = 10

P = os.environ.get("PAIRCARS_P", str(REPO_ROOT.parent / "P-AIRCARS-data/walkthrough/paircars"))
# Pipeline run the figures are made from (WT_RUN): the fixed P-AIRCARS run that keeps the Cen A flags.
# The original run with the flags lost is 1133236216_ch76-77_keep.
RUN = os.environ.get("WT_RUN", "1133236216_ch76-77_cenaflag")
SUN_MS = f"{P}/data/1133236216_ch76-77/1133236216_ch76-77.ms"
SUN_META = f"{P}/data/1133236216_ch76-77/1133236216.metafits"
W = glob.glob(f"{P}/work/{RUN}/20151204/*_target")[0]
CALTAB = f"{P}/out/{RUN}/20151204/calibrators/caltables"
FIG = REPO_ROOT / "figures/quiet2015/dec4_walkthrough"
PNG = os.environ.get("FIG_PNG_DIR")          # optional: also write PNG copies here for inspection
CHANS = (76, 77)
MHZ = {76: 97.28, 77: 98.56}
COL = {76: "tab:blue", 77: "tab:orange"}
C = 299792458.0
TAG = "1133236216_ch_{c}_t_20151204035005_20151204035405"


def sc_ms(c):
    return f"{W}/selfcal_{TAG.format(c=c)}.ms"


def int_prefix(c):
    return f"{W}/selfcal_{TAG.format(c=c)}_selfcal_int/intselfcal_selfcal_{TAG.format(c=c)}"


def save(fig, name):
    fig.savefig(FIG / name, dpi=150)
    if PNG:
        fig.savefig(os.path.join(PNG, name.replace(".svg", ".png")), dpi=80)
    plt.close(fig)
    print(FIG / name, f"{os.path.getsize(FIG / name) / 1e3:.0f} kB")


def ut(mjdsec):
    return Time(np.asarray(mjdsec) / 86400, format="mjd").datetime


def read_vis(ms, cols=("CORRECTED_DATA",)):
    t = table(ms, ack=False)
    out = dict(a1=t.getcol("ANTENNA1"), a2=t.getcol("ANTENNA2"), uvw=t.getcol("UVW"), flag=t.getcol("FLAG"),
               time=t.getcol("TIME"))
    for col in cols:
        out[col] = t.getcol(col)
    t.close()
    sw = table(ms + "/SPECTRAL_WINDOW", ack=False)
    out["freq"] = sw.getcol("CHAN_FREQ")[0]
    sw.close()
    out["q"] = np.hypot(out["uvw"][:, 0], out["uvw"][:, 1]) / (C / out["freq"].mean())   # baseline in wavelengths
    out["cross"] = out["a1"] != out["a2"]
    return out


def stokes_i(v, col):
    """Stokes I = (XX + YY) / 2 per row and channel; NaN where either is flagged."""
    f = v["flag"][..., 0] | v["flag"][..., 3]
    return np.where(f, np.nan, 0.5 * (v[col][..., 0] + v[col][..., 3]))


def read_cal(path):
    t = table(path, ack=False)
    g, f, tm, ant = t.getcol("CPARAM"), t.getcol("FLAG"), t.getcol("TIME"), t.getcol("ANTENNA1")
    t.close()
    return np.where(f, np.nan, g), tm, ant


def binned(x, y, edges):
    mid, med, lo, hi = [], [], [], []
    for a, b in zip(edges[:-1], edges[1:]):
        s = y[(x >= a) & (x < b) & np.isfinite(y)]
        if len(s) > 20:
            mid.append(np.sqrt(a * b)); med.append(np.median(s))
            lo.append(np.percentile(s, 16)); hi.append(np.percentile(s, 84))
    return map(np.array, (mid, med, lo, hi))


def parse_log(c):
    """Per round: calmode, threshold, wsclean flags, RMS-based dynamic range (last value logged after that round)."""
    rounds = []
    for line in open(f"{W}/logs/selfcal_1133236216_ch_{c}_int.log"):
        m = re.search(r"Selfcal iteration : (\d+), Threshold: ([\d.]+), Calibration mode: (\w+)", line)
        if m:
            rounds.append(dict(round=int(m[1]), threshold=float(m[2]), calmode=m[3], restore=False, uvflag=False))
        elif rounds and "wsclean -quiet" in line:
            r = rounds[-1]
            r["continue"] = " -continue " in line
            r["noneg"] = "-no-negative" in line
            r["scales"] = re.search(r"-multiscale-scales ([\d,]+)", line)[1]
            r["scale"] = float(re.search(r"-scale ([\d.]+)asec", line)[1])
            r["minuv"] = float(re.search(r"-minuv-l ([\d.]+)", line)[1])
            r["bias"] = float(re.search(r"-multiscale-scale-bias ([\d.]+)", line)[1])
        elif rounds and "gaincal(" in line:
            rounds[-1]["uvrange"] = re.search(r"uvrange='([^']+)'", line)[1]
        elif rounds and "Restoring previous round flag" in line:
            rounds[-1]["restore"] = True
        elif rounds and "Flagging in uv-domain data" in line:
            rounds[-1]["uvflag"] = True
        elif rounds and "RMS based dynamic ranges" in line:
            rounds[-1]["dr"] = float(line.split(":")[-1].strip().rstrip(".").split(",")[-1])
        elif rounds and "RMS of the images" in line:
            rounds[-1]["rms"] = float(line.split(":")[-1].split(",")[-1].split()[0])
    return rounds


LOG = {c: parse_log(c) for c in CHANS}
for c in CHANS:
    print(c, [(r["round"], r["calmode"], r["threshold"], r["dr"], r["continue"], r["restore"], r["uvflag"]) for r in LOG[c]])

# ================================================================================================
# B4.1  five snapshots, one per minute; the phase centre moves to the Sun
# ================================================================================================
z = np.load(REPO_ROOT / "data/quiet2015/dec4_walkthrough/dynspec_76-77.npz")
sun_t = z["sun_t"]
snaps = np.unique(table(sc_ms(76), ack=False).getcol("TIME"))
QUACK = 8 + 1           # QUACKTIM 4 s / 0.5 s = 8, and get_timeranges adds one (ms_metadata.py)
light = np.nanmedian(np.nan_to_num(z["sun_amp"][:, [1, 2, 3, 4, 5, 6, 9, 10, 11, 12, 13, 14]]), 1)
hdr = fits.getheader(SUN_META)
f_raw = table(SUN_MS + "/FIELD", ack=False); raw_pc = np.degrees(f_raw.getcol("PHASE_DIR")[0, 0]); f_raw.close()
f_sc = table(sc_ms(76) + "/FIELD", ack=False); new_pc = np.degrees(f_sc.getcol("PHASE_DIR")[0, 0]); f_sc.close()
new_pc[0] %= 360
tmid = Time(snaps[2] / 86400, format="mjd")
sun = get_sun(tmid)
sun_r_arcmin = np.degrees(np.arcsin(696000.0 / sun.distance.km)) * 60
print("B4.1 raw phase centre", raw_pc, "new", new_pc, "astropy Sun", sun.ra.deg, sun.dec.deg, "pointing", hdr["RA"], hdr["DEC"])

fig = plt.figure(figsize=(14, 5.6), constrained_layout=True)
gs = fig.add_gridspec(1, 2, width_ratios=[2.1, 1])
a = fig.add_subplot(gs[0])
a.plot(ut(sun_t), light, ".", ms=2.5, color="0.45", label="Sun, every 0.5 s time step (582 in the MS)", rasterized=True)
a.axvspan(ut(sun_t[0] - 0.25), ut(sun_t[QUACK - 1] + 0.25), color="tab:red", alpha=0.25, lw=0)
a.axvspan(ut(sun_t[-QUACK] - 0.25), ut(sun_t[-1] + 0.25), color="tab:red", alpha=0.25, lw=0,
          label=f"trimmed by the quack: first and last {QUACK} steps (4.5 s)")
for i, s in enumerate(snaps):
    if i % 2 == 0:
        a.axvspan(ut(s - 30), ut(min(s + 30, sun_t[-1])), color="tab:green", alpha=0.08, lw=0)
    y = light[np.argmin(abs(sun_t - s))]
    a.plot(ut(s), y, "o", ms=11, mfc="none", mec="k", mew=2)
    a.annotate(ut(s).strftime("%H:%M:%S.%f")[:11], (ut(s), y), (0, 22), textcoords="offset points", ha="center", fontsize=9)
a.plot([], [], "o", ms=9, mfc="none", mec="k", mew=2, label="the 5 snapshots used for self-calibration (one 0.5 s step each)")
a.fill_between([], [], color="tab:green", alpha=0.15, label="one 60 s gain solution interval (B5) per snapshot\n(interval edges drawn schematically)")
a.set_ylim(np.percentile(light[light > 0], 1) * 0.9, np.percentile(light, 99.9) * 1.04)
a.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M:%S"))
a.set_xlabel("UT, 4 December 2015")
a.set_ylabel("raw amplitude (correlator units)\nmedian over baselines and channels")
a.set_title("B4.1 (a) Which data self-calibration uses: one 0.5 s time step per minute")
a.legend(loc="lower center", fontsize=9, ncol=2, framealpha=0.9)

b = fig.add_subplot(gs[1])
dec0 = np.radians(new_pc[1])


def off(ra, dec):
    return ((ra - new_pc[0] + 180) % 360 - 180) * np.cos(dec0), dec - new_pc[1]


b.add_patch(Circle((0, 0), sun_r_arcmin / 60, color="gold", alpha=0.6, label=f"optical Sun (radius {sun_r_arcmin:.1f}′)"))
x, y = off(*raw_pc)
b.plot(x, y, "s", ms=9, color="tab:purple", label="phase centre in the raw MS\n(metafits RAPHASE/DECPHASE)")
b.plot(0, 0, "+", ms=16, mew=2.5, color="k", label="new phase centre: astropy Sun\nat 03:52:05.75 (middle snapshot)")
b.annotate("", (0, 0), (x, y), arrowprops=dict(arrowstyle="->", lw=1.5, color="tab:purple"))
sep = np.hypot(x, y) * 60
b.text(x / 2, y + 0.08, f"moved {sep:.0f}′", ha="center", color="tab:purple")
xp, yp = off(hdr["RA"], hdr["DEC"])
b.plot(xp, yp, "^", ms=9, color="tab:green", label="tile pointing direction\n(metafits RA/DEC)")
b.set_xlim(max(x, xp, 0) + 0.6, min(x, xp, 0) - 0.6)       # east to the left
b.set_ylim(min(y, yp, 0) - 0.6, max(y, yp, 0) + 0.6)
b.set_aspect("equal")
b.set_xlabel("ΔRA·cos(Dec) from the new centre (deg), east left")
b.set_ylabel("ΔDec (deg)")
b.set_title("B4.1 (b) The phase centre is moved to the Sun")
b.legend(fontsize=8.5, loc="upper left", framealpha=0.9)
save(fig, "B4_1_snapshots.svg")

# ================================================================================================
# B4.2  apply the Cen A tables: counts -> Jy
# ================================================================================================
fig, ax = plt.subplots(1, 3, figsize=(16, 5), constrained_layout=True)
b42 = {}
for c in CHANS:
    v = read_vis(sc_ms(c), ("DATA", "CORRECTED_DATA"))
    Ir, Ic = stokes_i(v, "DATA"), stokes_i(v, "CORRECTED_DATA")
    m = v["cross"] & (v["q"] > 10) & (v["q"] < 30)
    fr = v["freq"] / 1e6
    raw_spec, cal_spec = np.nanmedian(np.abs(Ir[m]), 0), np.nanmedian(np.abs(Ic[m]), 0)
    ratio = np.nanmedian(cal_spec / raw_spec)
    b42[c] = dict(raw=raw_spec, cal=cal_spec, fr=fr, ratio=ratio)
    ax[0].plot(fr, raw_spec, "o--", color=COL[c], label=f"{MHZ[c]} MHz, raw DATA")
    ax[1].plot(fr, cal_spec / 1e3, "o-", color=COL[c], label=f"{MHZ[c]} MHz, after the Cen A tables")
    if c == 76:   # amplitude vs baseline for one snapshot (the middle one), raw scaled and calibrated
        s = v["cross"] & (v["time"] == snaps[2])
        q = np.repeat(v["q"][s], Ir.shape[1])
        for arr, lab, colr, k in ((np.abs(Ir[s]).ravel() * ratio, f"raw DATA × {ratio:.0f} (scaled to compare)", "0.45", 0),
                                  (np.abs(Ic[s]).ravel(), "after the Cen A tables (Jy)", COL[c], 1)):
            if k:
                ax[2].plot(q, arr, ".", ms=1, color=colr, alpha=0.15, rasterized=True)
            mid, med, lo, hi = binned(q, arr, np.geomspace(3, 1500, 30))
            ax[2].plot(mid, med, color="k" if k else "0.3", lw=2 if k else 1.5, ls="-" if k else "--",
                       label=lab + ": median per bin")
            ax[2].fill_between(mid, lo, hi, color=colr, alpha=0.35 if k else 0.0, lw=0)
            if not k:
                ax[2].plot(mid, lo, ":", color="0.3", lw=1); ax[2].plot(mid, hi, ":", color="0.3", lw=1,
                                                                     label="raw × scale: 16 and 84 % per bin")
    print(f"B4.2 ch{c}: raw {raw_spec.round(0)} cal {cal_spec.round(-1)} ratio {ratio:.1f}")
ax[0].set_ylabel("|Stokes I| (correlator units)")
ax[0].set_title("Before: the Sun on 10–30 λ baselines,\nraw counts (median per fine channel)")
ax[1].set_ylabel("|Stokes I| (kJy)")
ax[1].set_title("After: the same baselines in Jy\n(Cen A bandpass × attenuation factor, B3.6)")
ax[1].set_ylim(0, 30)
low = b42[77]["fr"][-1]
gca, _, _ = read_cal(f"{CALTAB}/calibrator_1133236576_ch_77.bcal.att14.0")
gmed = np.nanmedian(np.abs(gca[:, :, 0]), 0)
jump = gmed[-1] / np.median(gmed[:-1]) - 1
print("B4.2 Cen A ch77 table median |g| X per channel", gmed.round(4), f"last channel +{100 * jump:.0f} %")
ax[1].annotate(f"{low + 1e-6:.2f} MHz: {b42[77]['cal'][-1] / 1e3:.1f} kJy, {100 * (1 - b42[77]['cal'][-1] / np.median(b42[77]['cal'][:-1])):.0f} % low.\n"
               "This channel has no Cen A solution\n(flagged for FM interference, A9);\n"
               f"its filled-in Cen A gain (B3.6) is {100 * jump:.0f} %\nabove its neighbours (X feed, median)", (low, b42[77]["cal"][-1] / 1e3), (97.0, 9),
               arrowprops=dict(arrowstyle="->"), fontsize=9)
for a in ax[:2]:
    a.set_xlabel("frequency (MHz)"); a.legend(fontsize=9, loc="lower left" if a is ax[0] else "lower right"); a.grid(alpha=0.3)
ax[0].set_ylim(0, 700)
ax[2].set_xscale("log"); ax[2].set_yscale("log"); ax[2].set_ylim(30, 1e5)
ax[2].set_xlabel("baseline length (wavelengths)"); ax[2].set_ylabel("|Stokes I| (Jy)")
ax[2].set_title("97.28 MHz, snapshot 03:52:05.75, every visibility.\nShaded: 16–84 % of the calibrated points per bin")
ax[2].legend(fontsize=9, loc="lower left"); ax[2].grid(alpha=0.3, which="both")
fig.suptitle("B4.2 Applying the Cen A tables to the five Sun snapshots: the raw counts become Jy on the Cen A (GLEAM-X) scale")
save(fig, "B4_2_apply_cenA.svg")

# ================================================================================================
# B5.1  imaging settings
# ================================================================================================
c = 76
L0 = LOG[c][0]
uvmax = float(L0["uvrange"].split("~")[1].replace("lambda", ""))
uvmin = float(L0["uvrange"].split("~")[0])
img0 = f"{int_prefix(c)}_selfcal_0_I_image.fits"
h0 = fits.getheader(img0); d0 = fits.getdata(img0)[0, 0]
pix = abs(h0["CDELT1"]) * 3600
n = h0["NAXIS1"]
v = read_vis(sc_ms(c), ("CORRECTED_DATA",))
Ic = stokes_i(v, "CORRECTED_DATA")
s = v["cross"] & (v["time"] == snaps[2])
qall = v["q"][v["cross"] & (v["time"] == snaps[2])]

fig = plt.figure(figsize=(17, 5.6), constrained_layout=True)
gs = fig.add_gridspec(1, 3, width_ratios=[1.25, 1, 1])
a = fig.add_subplot(gs[0])
q = np.repeat(v["q"][s], Ic.shape[1]); amp = np.abs(Ic[s]).ravel()
a.plot(q, amp, ".", ms=1.5, color=COL[c], alpha=0.5, rasterized=True)
a.axvspan(0.1, uvmin, color="tab:red", alpha=0.2, lw=0)
a.axvspan(uvmax, 3000, color="tab:red", alpha=0.2, lw=0)
a.text(3, 2e2, f"< {uvmin:.0f} λ: not used\n(Milky Way's\nlarge-scale glow;\nwsclean -minuv-l\nand gaincal)", ha="center", fontsize=9)
a.text(1600, 2e2, f"> {uvmax:.1f} λ\n(3000 m):\nnot used\nfor solving", ha="center", fontsize=9)
nin = np.mean((qall > uvmin) & (qall < uvmax))
a.set_xscale("log"); a.set_yscale("log"); a.set_xlim(0.8, 3000); a.set_ylim(50, 1e5)
a.set_xlabel("baseline length (wavelengths)"); a.set_ylabel("|Stokes I| (Jy), after the Cen A tables")
a.set_title(f"Baselines used for solving the gains: {uvmin:.0f}–{uvmax:.1f} λ\n({100 * nin:.1f} % of the {len(qall)} baselines; 97.28 MHz, one snapshot)")
a.grid(alpha=0.3, which="both")

b = fig.add_subplot(gs[1])
ext = np.array([-(n / 2) * pix, (n / 2) * pix, -(n / 2) * pix, (n / 2) * pix]) / 3600
b.imshow(d0, origin="lower", extent=ext, cmap="inferno", vmin=0, vmax=np.nanpercentile(d0, 99.9))
b.add_patch(Circle((0, 0), sun_r_arcmin / 60, fill=False, color="c", ls="--", lw=1))
b.add_patch(Rectangle((-20 * pix / 3600, -20 * pix / 3600), 40 * pix / 3600, 40 * pix / 3600, fill=False, color="w", lw=1))
b.set_xlabel("offset (deg)"); b.set_ylabel("offset (deg)")
b.set_title(f"The whole image: {n} × {n} pixels of {pix:.1f}″\n= {n * pix / 3600:.2f}° across (round 0, 97.28 MHz)")
b.text(0.55, 0.6, "zoom →", color="w")

zz = fig.add_subplot(gs[2])
hw = 20
cy = cx = n // 2
sub = d0[cy - hw:cy + hw, cx - hw:cx + hw]
zz.imshow(sub, origin="lower", extent=[-hw - 0.5, hw - 0.5, -hw - 0.5, hw - 0.5], cmap="inferno", vmin=0, vmax=np.nanmax(d0))
for k in range(-hw, hw + 1):
    zz.axhline(k - 0.5, color="w", lw=0.2, alpha=0.4); zz.axvline(k - 0.5, color="w", lw=0.2, alpha=0.4)
bm, bn = h0["BMAJ"] * 3600 / pix, h0["BMIN"] * 3600 / pix
zz.add_patch(Ellipse((-hw + 5, hw - 5), bn, bm, angle=-h0["BPA"], fill=False, color="w", lw=2))
zz.text(-hw + 9, hw - 5, f"PSF (restoring beam)\n{h0['BMAJ'] * 60:.1f}′ × {h0['BMIN'] * 60:.1f}′", color="w", va="center", fontsize=9)
zz.add_patch(Circle((0, 0), sun_r_arcmin * 60 / pix, fill=False, color="w", ls="--", lw=1))
scales = [int(x) for x in L0["scales"].split(",")]
xs = -hw + 2
for sc in scales:
    dsz = max(sc, 1)
    zz.add_patch(Circle((xs + dsz / 2, -hw + 2.5 + dsz / 2), dsz / 2, fill=sc == 0, color="c", lw=1.8))
    zz.text(xs + dsz / 2, -hw + 3.2 + dsz, f"{sc}", color="c", ha="center", fontsize=10, fontweight="bold")
    xs += dsz + 1.5
zz.text(hw - 1.5, -hw + 1.5, f"multiscale sizes\n(pixels),\nbias {L0['bias']}", color="c", fontsize=9, ha="right", va="bottom")
zz.set_xlabel("pixels"); zz.set_ylabel("pixels")
zz.set_title(f"Zoom: 40 × 40 pixels of {pix:.1f}″ (≈ PSF / 3).\nDashed: optical disc. Cyan: multiscale sizes")
fig.suptitle("B5.1 Imaging settings of the intensity self-calibration (97.28 MHz; 98.56 MHz differs only slightly, see the table)")
save(fig, "B5_1_imaging.svg")
print("B5.1 pix", pix, "beam", h0["BMAJ"] * 60, h0["BMIN"] * 60, "frac baselines in range", nin)

# ================================================================================================
# B5.2  starting model and the mask
# ================================================================================================
QS_POLY = np.poly1d([-1.93715165e-06, 7.84627718e-04, -3.15744433e-02, 2.32834400e-01])   # selfcal_utils.py:194, sfu


def qs_flux(fmhz):
    return QS_POLY(fmhz) * 1e4


def sun_dia(fmhz):           # imaging.py:34, arcmin (White 2016)
    return round(32 + 2.2 * (fmhz / 1e3) ** -0.6, 2)


fig, ax = plt.subplots(1, 3, figsize=(17, 5.4), constrained_layout=True)
for i, c in enumerate(CHANS):
    v = read_vis(sc_ms(c), ("CORRECTED_DATA",))
    Ic = stokes_i(v, "CORRECTED_DATA")
    fm = v["freq"].mean() / 1e6
    S, th = qs_flux(fm), sun_dia(fm)
    s = v["cross"] & (v["q"] < 300)
    q = np.repeat(v["q"][s], Ic.shape[1]); amp = np.abs(Ic[s]).ravel()
    a = ax[0]
    a.plot(q, amp / 1e3, ".", ms=1, color=COL[c], alpha=0.08, rasterized=True)
    mid, med, lo, hi = binned(q, amp, np.linspace(0, 300, 31))
    a.plot(mid, med / 1e3, "o", ms=6, color=COL[c], mec="k", zorder=5, label=f"{MHZ[c]} MHz data (dots), median per bin")
    qq = np.linspace(0, 300, 300)
    model = S * np.exp(-(np.pi * np.radians(th / 60) * qq) ** 2 / (4 * np.log(2)))
    a.plot(qq, model / 1e3, "-", color=COL[c], lw=2.5, zorder=6, label=f"Gaussian model: {S / 1e3:.1f} kJy, FWHM {th:.1f}′")
    print(f"B5.2 ch{c}: model {S:.0f} Jy fwhm {th}'; data median 10-20 lambda {np.nanmedian(amp[(q > 10) & (q < 20)]):.0f}")
a.axvline(100, color="k", ls=":")
a.text(102, 27, "the first phase-only solve\nuses baselines < 100 λ only", fontsize=9)
a.set_xlim(0, 300); a.set_ylim(0, 32)
a.set_xlabel("baseline length (wavelengths)"); a.set_ylabel("|Stokes I| (kJy)")
a.set_title("The starting model against the data (after the Cen A tables)")
a.legend(fontsize=8.5, loc="center right")
for i, c in enumerate(CHANS):
    a = ax[i + 1]
    img = f"{int_prefix(c)}_selfcal_0_I_image.fits"
    h = fits.getheader(img); d = fits.getdata(img)[0, 0]
    mk = fits.getdata(f"{int_prefix(c)}_solar-mask.fits")[0, 0]
    pixd = abs(h["CDELT1"])
    nn = h["NAXIS1"]; c0 = h["CRPIX1"] - 1           # 0-based index of the phase centre
    ext = [(-0.5 - c0) * pixd, (nn - 0.5 - c0) * pixd, (-0.5 - c0) * pixd, (nn - 0.5 - c0) * pixd]
    ext = [-ext[0], -ext[1], ext[2], ext[3]]          # RA increases to the left
    a.imshow(d, origin="lower", extent=ext, cmap="inferno", vmin=0, vmax=np.nanpercentile(d, 99.9))
    a.contour(mk, levels=[0.5], colors="lime", linewidths=1.5, extent=ext, origin="lower")
    yy, xx = np.nonzero(mk)
    mx, my = -(xx.mean() - c0) * pixd, (yy.mean() - c0) * pixd
    a.plot(mx, my, "x", color="lime", ms=9, mew=2)
    a.plot(0, 0, "+", color="c", ms=14, mew=2)
    a.add_patch(Circle((0, 0), sun_r_arcmin / 60, fill=False, color="c", ls="--"))
    # what the paper would do: centroid of the region above 20 sigma (here on the round-9 image)
    r9 = fits.getdata(f"{int_prefix(c)}_selfcal_9_I_image.fits")[0, 0]
    res9 = fits.getdata(f"{int_prefix(c)}_selfcal_9_I_residual.fits")[0, 0]
    sig = np.nanstd(np.r_[res9[:40].ravel(), res9[-40:].ravel()])
    yy2, xx2 = np.nonzero(r9 > 20 * sig)
    w = r9[yy2, xx2]
    px_, py_ = -(np.sum(xx2 * w) / w.sum() - c0) * pixd, (np.sum(yy2 * w) / w.sum() - c0) * pixd
    a.plot(px_, py_, "D", mfc="none", mec="w", ms=8, mew=1.5)
    lim = 1.15
    a.set_xlim(lim, -lim); a.set_ylim(-lim, lim)
    a.set_xlabel("ΔRA (deg), east left"); a.set_ylabel("ΔDec (deg)")
    a.set_title(f"{MHZ[c]} MHz: round-0 image and the clean mask")
    a.text(0.02, 0.02, f"mask centre (green ×): {np.hypot(mx, my) * 60:.1f}′ from the phase centre\n"
                       f"round-9 centroid above 20σ (white ◇): {np.hypot(px_, py_) * 60:.1f}′",
           transform=a.transAxes, color="w", fontsize=8.5, va="bottom", bbox=dict(fc="k", alpha=0.6))
    print(f"B5.2 ch{c}: mask centre offset {mx * 60:.1f},{my * 60:.1f}' ; 20sigma centroid {px_ * 60:.1f},{py_ * 60:.1f}' (sigma {sig:.2f})")
ax[1].plot([], [], "-", color="lime", label="clean mask: 50′ circle around\nthe brightest pixel of a dirty image")
ax[1].plot([], [], "+", color="c", ms=10, mew=2, label="phase centre = optical Sun centre")
ax[1].plot([], [], "--", color="c", label="optical disc")
ax[1].legend(fontsize=8, loc="upper right", framealpha=0.85)
fig.suptitle("B5.2 Starting model and position. Left: the Gaussian model that the first phase-only solve lines the data up on. "
             "Middle, right: the region where cleaning is allowed")
save(fig, "B5_2_start_model.svg")

# ================================================================================================
# B5.3  one round: schematic + what step 4 (solve) and step 8 (uv flagging) do here
# ================================================================================================
fig = plt.figure(figsize=(17, 7.6), constrained_layout=True)
gs = fig.add_gridspec(2, 3, width_ratios=[1.35, 1, 1])
s0 = fig.add_subplot(gs[:, 0]); s0.axis("off"); s0.set_xlim(0, 10); s0.set_ylim(0, 10)
steps = [("1", "clear MODEL_DATA (unless wsclean -continue)", "0.9"),
         ("2", "wsclean: image CORRECTED_DATA, clean inside the mask\n to 5/4/3σ → clean model into MODEL_DATA", "#ffe9b3"),
         ("3", "from round 5: take back last round's uv flags", "0.9"),
         ("4", "gaincal: solve G against MODEL_DATA, from DATA,\n one solution per 60 s (= per snapshot)", "#cde4f7"),
         ("5", "rflag the table (5σ); divide each feed's gains\n by their median amplitude", "#cde4f7"),
         ("6", "ap rounds: bandpass solve, same flag + median (B6)", "#cde4f7"),
         ("7", "applycal: DATA ÷ (gains) → CORRECTED_DATA", "#d7f0d0"),
         ("8", "from round 4: save flags; flag the residual in the uv\n plane at 10, 7, 5 MAD (30 baseline-length bins)", "#f7d0d0")]
yb = 9.55
for k, (num, txt, colr) in enumerate(steps):
    hgt = 0.95 if "\n" in txt else 0.65
    s0.add_patch(FancyBboxPatch((0.3, yb - hgt), 9.4, hgt, boxstyle="round,pad=0.05", fc=colr, ec="k", lw=0.8))
    s0.text(0.55, yb - hgt / 2, num, fontsize=12, fontweight="bold", va="center")
    s0.text(1.1, yb - hgt / 2, txt, fontsize=9.5, va="center")
    if k < len(steps) - 1:
        s0.annotate("", (5, yb - hgt - 0.28), (5, yb - hgt - 0.05), arrowprops=dict(arrowstyle="->"))
    yb -= hgt + 0.33
s0.text(5, 0.05, "→ next round: the new CORRECTED_DATA is imaged again", ha="center", fontsize=9.5, style="italic")
s0.set_title("One round of intensity self-calibration (schematic, no data)")

# step 4: each round's table stands alone, but the phases converge
c = 76
ph = []
for r in range(10):
    g, tm, ant = read_cal(f"{int_prefix(c)}_selfcal_{r}.gcal")
    ph.append(np.angle(g[:, 0, :], deg=True))
ph = np.array(ph)       # (round, row, feed)
a = fig.add_subplot(gs[0, 1])
for cc in CHANS:
    phc = np.array([np.angle(read_cal(f"{int_prefix(cc)}_selfcal_{r}.gcal")[0][:, 0, :], deg=True) for r in range(10)])
    dif = np.abs((phc - phc[-1] + 180) % 360 - 180)
    a.plot(range(10), np.nanmedian(dif, axis=(1, 2)), "o-", color=COL[cc], label=f"{MHZ[cc]} MHz, median over tiles and snapshots")
    a.plot(range(10), np.nanpercentile(dif, 90, axis=(1, 2)), "s:", color=COL[cc], ms=4, label=f"{MHZ[cc]} MHz, 90th percentile")
a.set_xlabel("round"); a.set_ylabel("|phase − round-9 phase| (deg)")
a.set_title("Step 4: each round's gain table is solved from DATA\nanew, yet the phases settle on the round-9 answer")
a.legend(fontsize=8); a.grid(alpha=0.3); a.set_xticks(range(10))

# step 5: median normalisation, round 9 amplitudes of both feeds
a = fig.add_subplot(gs[1, 1])
for cc in CHANS:
    g = read_cal(f"{int_prefix(cc)}_selfcal_9.gcal")[0][:, 0, :]
    for k, ls in ((0, "-"), (1, "--")):
        amp = np.abs(g[:, k]); amp = amp[np.isfinite(amp)]
        a.hist(amp, np.linspace(0.6, 1.4, 61), histtype="step", color=COL[cc], ls=ls, lw=1.5,
               label=f"{MHZ[cc]} MHz, feed {'XY'[k]}: median {np.median(amp):.3f}")
a.axvline(1, color="k", lw=0.8)
a.set_xlabel("|gain|, round 9"); a.set_ylabel("tiles × snapshots")
a.set_title("Step 5: after dividing by the median, each feed's\ntypical gain is 1, so the Cen A flux scale is kept")
a.legend(fontsize=8)

# step 8: uv-plane flagging of the residual, round 4 (state before = .round4, after = .round5)
a = fig.add_subplot(gs[:, 2])
c = 77
before = read_vis(f"{int_prefix(c)}.ms.round4", ())
after = read_vis(f"{int_prefix(c)}.ms.round5", ("CORRECTED_DATA", "MODEL_DATA"))
res = np.abs(after["CORRECTED_DATA"][..., 0] - after["MODEL_DATA"][..., 0])     # XX residual
new = after["flag"][..., 0] & ~before["flag"][..., 0]
keep = ~after["flag"][..., 0]
cr = after["cross"]
qq = np.repeat(after["q"][cr], res.shape[1]).reshape(-1, res.shape[1])
a.plot(qq[keep[cr]], res[cr][keep[cr]], ".", ms=1, color="0.55", alpha=0.3, rasterized=True, label="kept")
a.plot(qq[new[cr]], res[cr][new[cr]], ".", ms=2.5, color="tab:red", alpha=0.7, rasterized=True,
       label=f"newly flagged in round 4: {100 * new[cr].mean():.1f} %")
a.set_xscale("log"); a.set_yscale("log"); a.set_xlim(3, 2000)
a.set_xlabel("baseline length (wavelengths)"); a.set_ylabel("|residual| = |CORRECTED − MODEL|, XX (Jy)")
a.set_title("Step 8 on our data (98.56 MHz, round 4): the residual\nof every visibility; red = flagged as an outlier")
a.legend(fontsize=9, markerscale=6, loc="upper right")
fl = {}
for cc in CHANS:
    fl[cc] = [np.mean(table(f"{int_prefix(cc)}.ms.round{k}", ack=False).getcol("FLAG")) for k in range(1, 10)]
a.text(0.03, 0.03, "flagged fraction of the self-cal data after rounds 0–8:\n" +
       "\n".join(f"{MHZ[cc]} MHz: " + " ".join(f"{100 * x:.1f}" for x in fl[cc]) + " %" for cc in CHANS),
       transform=a.transAxes, fontsize=8.5, va="bottom", bbox=dict(fc="w", alpha=0.85))
print("B5.3 flagged fraction after rounds 0-8:", {cc: np.round(np.array(fl[cc]) * 100, 2) for cc in CHANS},
      "new flags ch77 round4 (XX, cross):", new[cr].mean())
fig.suptitle("B5.3 One round of intensity self-calibration: the eight steps, and three of them seen in the data")
save(fig, "B5_3_one_round.svg")

# ================================================================================================
# B5.4  the schedule
# ================================================================================================


def image_numbers(c, r):
    h = fits.getheader(f"{int_prefix(c)}_selfcal_{r}_I_image.fits")
    d = fits.getdata(f"{int_prefix(c)}_selfcal_{r}_I_image.fits")[0, 0]
    pixd = abs(h["CDELT1"])
    nn = h["NAXIS1"]; c0 = h["CRPIX1"] - 1
    yy, xx = np.mgrid[:nn, :nn]
    rr = np.hypot(xx - c0, yy - c0) * pixd * 60
    beam = np.pi * h["BMAJ"] * h["BMIN"] / (4 * np.log(2)) / pixd ** 2
    return np.nansum(d[rr < 2 * sun_r_arcmin]) / beam, np.nanmax(d)


fig = plt.figure(figsize=(15, 9))
gs = fig.add_gridspec(3, 1, height_ratios=[1.25, 1, 1], left=0.16, right=0.98, top=0.86, bottom=0.07, hspace=0.25)
a = fig.add_subplot(gs[0])
sched = LOG[76]
# Same schedule in both channels (the "continue" flag may differ by one round, e.g. round 8 in the fixed run).
assert [(r["calmode"], r["threshold"], r["restore"], r["uvflag"]) for r in sched] == \
       [(r["calmode"], r["threshold"], r["restore"], r["uvflag"]) for r in LOG[77]], "channels differ"
rows = [("solve", lambda r: "phase\nonly" if r["calmode"] == "p" else "amp. +\nphase", lambda r: "#cde4f7" if r["calmode"] == "p" else "#8fc1ea"),
        ("clean threshold", lambda r: f"{r['threshold']:.0f}σ", lambda r: {5: "#fff1c9", 4: "#ffd97a", 3: "#ffbf3a"}[int(r["threshold"])]),
        ("bandpass solved (B6)", lambda r: "yes" if r["calmode"] == "ap" else "–", lambda r: "#d7f0d0" if r["calmode"] == "ap" else "w"),
        ("negative clean comps.", lambda r: "not\nallowed" if r["noneg"] else "allowed", lambda r: "0.88" if r["noneg"] else "w"),
        ("wsclean -continue", lambda r: "yes" if r["continue"] else "–", lambda r: "0.88" if r["continue"] else "w"),
        ("uv flagging (step 8)", lambda r: "yes" if r["uvflag"] else "–", lambda r: "#f7d0d0" if r["uvflag"] else "w"),
        ("flags taken back (step 3)", lambda r: "yes" if r["restore"] else "–", lambda r: "#f7d0d0" if r["restore"] else "w")]
for i, (lab, txt, colr) in enumerate(rows):
    y = len(rows) - 1 - i
    a.text(-0.6, y, lab, ha="right", va="center", fontsize=9.5, clip_on=False)
    for r in sched:
        a.add_patch(Rectangle((r["round"] - 0.47, y - 0.45), 0.94, 0.9, fc=colr(r), ec="0.6", lw=0.6))
        a.text(r["round"], y, txt(r), ha="center", va="center", fontsize=8.5)
a.set_xlim(-0.5, 9.5); a.set_ylim(-0.6, len(rows) - 0.4)
a.set_xticks(range(10)); a.set_yticks([]); a.xaxis.tick_top()
for sp in a.spines.values():
    sp.set_visible(False)
a.set_title("The schedule as the pipeline logged it (identical for both coarse channels)", pad=18)

b = fig.add_subplot(gs[1])
for cc in CHANS:
    b.plot([r["round"] for r in LOG[cc]], [r["dr"] for r in LOG[cc]], "o-", color=COL[cc], label=f"{MHZ[cc]} MHz")
b.axvline(3.5, color="k", ls="--", lw=1); b.axvline(6.5, color="k", ls=":", lw=1)
b.text(3.55, 0.04, " log: 'Dynamic range converged.\n Changing calmode to ap'; threshold → 4σ", transform=b.get_xaxis_transform(), va="bottom", fontsize=8.5)
b.text(6.55, 0.04, " threshold → 3σ", transform=b.get_xaxis_transform(), va="bottom", fontsize=8.5)
b.set_ylabel("dynamic range\n(peak / RMS, from the log)"); b.legend(fontsize=9, loc="center right"); b.grid(alpha=0.3)
b.set_xlim(-0.5, 9.5); b.set_xticks(range(10))
e = fig.add_subplot(gs[2], sharex=b)
nums = {cc: np.array([image_numbers(cc, r) for r in range(10)]) for cc in CHANS}
for cc in CHANS:
    e.plot(range(10), nums[cc][:, 0] / 1e3, "o-", color=COL[cc], label=f"{MHZ[cc]} MHz")
e.axvline(3.5, color="k", ls="--", lw=1); e.axvline(6.5, color="k", ls=":", lw=1)
e.set_ylabel(f"flux inside 2 R☉\nof the image (kJy)"); e.set_xlabel("self-calibration round"); e.grid(alpha=0.3)
e.legend(fontsize=9, loc="upper right")
fig.suptitle("B5.4 The schedule of the intensity self-calibration, and how the images change along it (see Figure A7b for the images)")
save(fig, "B5_4_schedule.svg")
for cc in CHANS:
    print(f"B5.4 ch{cc}: DR", [r["dr"] for r in LOG[cc]], "flux kJy", (nums[cc][:, 0] / 1e3).round(2))

# ================================================================================================
# B6  bandpass self-calibration
# ================================================================================================
fig, ax = plt.subplots(1, 3, figsize=(17, 5.4), constrained_layout=True)
b6 = {}
for i, cc in enumerate(CHANS):
    sw = table(f"{int_prefix(cc)}_selfcal_9.bcal/SPECTRAL_WINDOW", ack=False); fr = sw.getcol("CHAN_FREQ")[0] / 1e6; sw.close()
    a = ax[i]
    g, _, _ = read_cal(f"{int_prefix(cc)}_selfcal_9.bcal")      # (tile, chan, feed)
    for k, colr in ((0, "tab:blue"), (1, "tab:red")):
        amp = np.abs(g[:, :, k])
        a.plot(fr, amp.T, "-", color=colr, alpha=0.12, lw=0.8)
        a.plot(fr, np.nanmedian(amp, 0), "o-", color=colr, lw=2.5, label=f"feed {'XY'[k]}: median over tiles")
        for r in range(4, 9):
            gr = read_cal(f"{int_prefix(cc)}_selfcal_{r}.bcal")[0]
            a.plot(fr, np.nanmedian(np.abs(gr[:, :, k]), 0), ":", color=colr, lw=1, alpha=0.8)
    a.plot([], [], ":", color="k", label="medians of rounds 4–8 (mostly hidden: the same)")
    nt = np.sum(np.isfinite(g[:, :, 0]), 0)
    for x_, n_ in zip(fr, nt):
        a.text(x_, 0.63, f"{n_}", ha="center", fontsize=9, color="tab:blue")
    a.text(fr[0] - 0.09, 0.66, "tiles with an X solution:", fontsize=9, color="tab:blue")
    print(f"B6 ch{cc}: tiles with X solution per channel", nt, "Y", np.sum(np.isfinite(g[:, :, 1]), 0))
    a.plot([], [], "-", color="0.5", alpha=0.5, label="one tile (round 9)")
    a.axhline(1, color="k", lw=0.6)
    nfl = np.mean(np.all(~np.isfinite(g), axis=(1, 2)))
    a.set_ylim(0.6, 1.4); a.set_xlabel("frequency (MHz)"); a.set_ylabel("|B| (bandpass amplitude)")
    a.set_title(f"{MHZ[cc]} MHz: bandpass solved on the Sun, round 9\n"
                f"({100 * np.mean(~np.isfinite(g)):.0f} % of the solutions flagged)")
    a.legend(fontsize=8.5, loc="upper left")
    b6[cc] = (fr, g)
    print(f"B6 ch{cc}: median |B| X", np.nanmedian(np.abs(g[:, :, 0]), 0).round(3), "Y", np.nanmedian(np.abs(g[:, :, 1]), 0).round(3),
          "flag frac", np.mean(~np.isfinite(g)).round(3))
# effect on the data: short-baseline |I| per fine channel, before (Cen A only) and after round 9
a = ax[2]
for cc in CHANS:
    v0 = read_vis(f"{int_prefix(cc)}.ms.round4", ("CORRECTED_DATA",))     # state after round 3 (phase only)
    v9 = read_vis(f"{int_prefix(cc)}.ms.round9", ("CORRECTED_DATA",))     # state after round 8 (= lastround)
    for vv, ls, lab in ((v0, "--", "after round 3 (phase only, no bandpass yet)"), (v9, "-", "after round 8 (amp + phase + bandpass)")):
        I = stokes_i(vv, "CORRECTED_DATA"); m = vv["cross"] & (vv["q"] > 10) & (vv["q"] < 30)
        sp = np.nanmedian(np.abs(I[m]), 0)
        a.plot(vv["freq"] / 1e6, sp / 1e3, "o" + ls, color=COL[cc], label=f"{MHZ[cc]} MHz, {lab}")
        print(f"B6 ch{cc} {lab}: |I| 10-30 lambda", sp.round(-1))
a.set_ylim(10, 28); a.set_xlabel("frequency (MHz)"); a.set_ylabel("|Stokes I| on 10–30 λ baselines (kJy)")
a.set_title("Effect on the Sun's data, per fine channel\n(median over baselines and snapshots)")
a.legend(fontsize=8, loc="lower left"); a.grid(alpha=0.3)
fig.suptitle("B6 Bandpass self-calibration: in every amplitude-and-phase round (4–9) a bandpass is solved on the Sun "
             "and divided by its median, so only the shape across the 6 fine channels changes")
save(fig, "B6_bandpass_selfcal.svg")
