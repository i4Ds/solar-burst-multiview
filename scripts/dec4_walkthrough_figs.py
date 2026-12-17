#!/usr/bin/env python3
"""Illustrations for Part A of docs/paircars-walkthrough-dec4.md, all from the 4 Dec 2015 data
(coarse channels 76-77) and the kept P-AIRCARS run, as copied to the Mac.
Reads P-AIRCARS-data/walkthrough/paircars (override with PAIRCARS_P) and
data/quiet2015/dec4_walkthrough/dynspec_76-77.npz. Writes figures/quiet2015/dec4_walkthrough/A*.svg."""
import glob
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as _plt
_plt.rcParams["svg.fonttype"] = "none"   # real text in the SVG: sharp when zoomed
import matplotlib.pyplot as plt
import numpy as np
from astropy.io import fits
from casacore.tables import table

from solarburst.config import REPO_ROOT

P = os.environ.get("PAIRCARS_P", str(REPO_ROOT.parent / "P-AIRCARS-data/walkthrough/paircars"))
# Pipeline run the figures are made from (WT_RUN): the fixed P-AIRCARS run that keeps the Cen A flags.
# The original run with the flags lost is 1133236216_ch76-77_keep.
RUN = os.environ.get("WT_RUN", "1133236216_ch76-77_cenaflag")
SUN = f"{P}/data/1133236216_ch76-77/1133236216_ch76-77.ms"
OUT = f"{P}/out/{RUN}/20151204"
FIG = REPO_ROOT / "figures/quiet2015/dec4_walkthrough"
FIG.mkdir(parents=True, exist_ok=True)
BAD = {"Tile034", "Tile075", "Tile102", "Tile107", "Tile121", "Tile142", "Tile144", "Tile153",
       "Tile157", "Tile163", "Tile166"}
C = 299792458.0


def save(fig, name):
    fig.savefig(FIG / name, dpi=150)
    plt.close(fig)
    print(FIG / name)


def one_snapshot(ms, t_index=120):
    """Rows of one time step: uvw (m), antenna names, DATA, FLAG."""
    t = table(ms, ack=False)
    times = np.unique(t.getcol("TIME", 0, 200000))
    sub = t.query(f"TIME=={float(times[min(t_index, len(times) - 1)])!r} && ANTENNA1!=ANTENNA2")
    out = dict(uvw=sub.getcol("UVW"), a1=sub.getcol("ANTENNA1"), a2=sub.getcol("ANTENNA2"),
               data=sub.getcol("DATA"), flag=sub.getcol("FLAG"), time=sub.getcell("TIME", 0))
    sub.close(); t.close()
    return out


# A1: the array --------------------------------------------------------------------------------
ant = table(SUN + "/ANTENNA", ack=False)
names, pos = ant.getcol("NAME"), ant.getcol("POSITION"); ant.close()
lon, lat = np.radians(116.67082), np.radians(-26.70331)        # MWA, for local east/north
d = pos - pos.mean(0)
east = -np.sin(lon) * d[:, 0] + np.cos(lon) * d[:, 1]
north = -np.sin(lat) * np.cos(lon) * d[:, 0] - np.sin(lat) * np.sin(lon) * d[:, 1] + np.cos(lat) * d[:, 2]
bad = np.array([n in BAD for n in names])
fig, ax = plt.subplots(1, 2, figsize=(13, 6), constrained_layout=True)
for a, lim in ((ax[0], None), (ax[1], 400)):
    a.scatter(east[~bad], north[~bad], s=14, c="tab:blue", label="tile")
    a.scatter(east[bad], north[bad], s=40, c="tab:red", marker="x", label="broken tile (metafits), 11")
    a.set_aspect("equal"); a.set_xlabel("east (m)"); a.set_ylabel("north (m)")
    if lim:
        a.set_xlim(-lim, lim); a.set_ylim(-lim, lim)
ax[0].set_title(f"All {len(names)} tiles: a dense core and outliers up to ~1.5 km")
ax[1].set_title("The core (±400 m)")
for n, x, y in zip(names, east, north):
    if n in BAD and abs(x) < 400 and abs(y) < 400:
        ax[1].annotate(n.replace("Tile", ""), (x, y), fontsize=7, color="tab:red", xytext=(3, 3), textcoords="offset points")
ax[0].legend(loc="lower left")
fig.suptitle("A1. The MWA in 2015: 128 tiles. Red: the 11 tiles the observatory marked as broken on 4 Dec 2015 (B2, B3.2)")
save(fig, "A1_array.svg")

# A2: baselines, uv plane, amplitude vs baseline -------------------------------------------------
s = one_snapshot(SUN)
sw = table(SUN + "/SPECTRAL_WINDOW", ack=False); fr = sw.getcol("CHAN_FREQ")[0]; sw.close()
lam = C / 97.28e6
uvm = np.hypot(s["uvw"][:, 0], s["uvw"][:, 1])
amp = np.abs(s["data"][:, 1:7, 0]).mean(1)     # XX, mean of the 6 good fine channels of coarse channel 76
okrow = ~s["flag"][:, 1:7, 0].any(1)
badrow = np.isin(np.array(names)[s["a1"]], list(BAD)) | np.isin(np.array(names)[s["a2"]], list(BAD))
fig, ax = plt.subplots(1, 3, figsize=(18, 5.6), constrained_layout=True)
u, v = s["uvw"][:, 0] / lam, s["uvw"][:, 1] / lam
ax[0].plot(np.r_[u, -u], np.r_[v, -v], ",", color="k", rasterized=True)
ax[0].set_aspect("equal"); ax[0].set_xlim(-600, 600); ax[0].set_ylim(-600, 600)
ax[0].set_xlabel("u (wavelengths, λ)"); ax[0].set_ylabel("v (λ)")
ax[0].set_title("uv plane of one 0.5 s snapshot at 97.28 MHz\n(each dot is one baseline; ±600 λ shown)")
ax[1].hist(uvm / lam, bins=np.logspace(0, 3.8, 60), color="tab:gray")
ax[1].set_xscale("log"); ax[1].set_xlabel("baseline length (λ at 97.28 MHz)"); ax[1].set_ylabel("number of baselines")
for (x, lab, c), yf in zip(((10, "10 λ: shortest used\nin self-cal (B5.1)", "tab:green"), (36.3, "36.3 λ = 112 m: shortest\nfor the Cen A model (B3.2)", "tab:purple"),
                  (100, "100 λ: first alignment\nsolve (B5.2)", "tab:orange"), (972.8, "972.8 λ = 3000 m:\nlongest for Cen A", "tab:purple")), (0.97, 0.80, 0.63, 0.97)):
    ax[1].axvline(x, color=c, ls="--"); ax[1].text(x * 1.05 if x < 500 else x * 0.95, ax[1].get_ylim()[1] * yf, lab, color=c, fontsize=8, va="top", ha="left" if x < 500 else "right",
                                               bbox=dict(fc="w", ec="none", alpha=0.8))
ax[1].set_title("8128 baselines: how long they are")
sel = okrow & ~badrow
ax[2].loglog(uvm[sel] / lam, amp[sel], ".", ms=2, alpha=0.4, color="tab:orange", label="good tiles", rasterized=True)
ax[2].loglog(uvm[badrow] / lam, amp[badrow], ".", ms=2, alpha=0.4, color="tab:red", label="baselines with a broken tile", rasterized=True)
ax[2].set_xlabel("baseline length (λ)"); ax[2].set_ylabel("raw amplitude |XX| (correlator units)")
ax[2].set_title("Raw visibility amplitude of the Sun vs baseline length\nthe disc is seen whole below ~30 λ and resolved out by ~100 λ")
ax[2].legend(markerscale=6)
from astropy.time import Time
fig.suptitle(f"A2. Baselines on 4 Dec 2015, one snapshot at {Time(s['time'] / 86400, format='mjd').datetime:%H:%M:%S} UT, coarse channel 76 (raw data, before calibration)")
save(fig, "A2_baselines.svg")

# A3: coarse channels and fine channels -----------------------------------------------------------
pairs = [(62, 63), (69, 70), (76, 77), (84, 85), (93, 94), (103, 104), (113, 114), (125, 126), (139, 140), (153, 154), (169, 170), (187, 188)]
z = np.load(REPO_ROOT / "data/quiet2015/dec4_walkthrough/dynspec_76-77.npz")
fig, ax = plt.subplots(2, 1, figsize=(14, 7.5), constrained_layout=True, gridspec_kw={"height_ratios": [1, 2]})
for p in pairs:
    for ch in p:
        f0 = ch * 1.28
        ax[0].axvspan(f0 - 0.64, f0 + 0.64, ymax=0.75, color="tab:red" if p == (76, 77) else "tab:blue", alpha=0.9)
    ax[0].text(np.mean(p) * 1.28, 1.05, f"{p[0]}-{p[1]}", ha="center", fontsize=8, color="tab:red" if p == (76, 77) else "k")
ax[0].set_xlim(70, 245); ax[0].set_ylim(0, 1.3); ax[0].set_yticks([]); ax[0].set_xlabel("frequency (MHz)")
ax[0].set_title("The 24 coarse channels of the 2015 solar observations: 12 pairs of neighbouring 1.28 MHz channels (numbers = channel numbers; red: this walkthrough)")
f = z["sun_f"]; spec = np.nanmedian(z["sun_amp"], axis=0)
ax[1].bar(f, spec, width=0.15, color=["0.7" if i % 8 in (0, 7) else "tab:orange" for i in range(len(f))])
for k, ch in enumerate((76, 77)):
    ax[1].axvspan(ch * 1.28 - 0.64, ch * 1.28 + 0.64, color="tab:blue", alpha=0.07)
    ax[1].text(ch * 1.28, spec.max() * 1.08, f"coarse channel {ch}, {ch * 1.28:.2f} MHz\n8 fine channels of 160 kHz", ha="center")
for i in range(len(f)):
    if i % 8 in (0, 7):
        ax[1].text(f[i], spec[i] * 1.01, "dropped", ha="center", va="bottom", fontsize=7, color="0.4", rotation=90)
ax[1].set_ylim(0, spec.max() * 1.3); ax[1].set_xlabel("frequency (MHz)"); ax[1].set_ylabel("raw amplitude, median (correlator units)")
ax[1].set_title("Inside one pair: the Sun's raw spectrum per fine channel (median over all baselines and time). Grey: edge channels P-AIRCARS drops (B3.1)\nNote: in these data the edge and centre channels are *higher*, not lower (see A3 text)")
fig.suptitle("A3. Coarse channels and fine channels")
save(fig, "A3_channels.svg")

# A2b: image = clean model (convolved) + residual; A5: Stokes I Q U V ------------------------
imdir = glob.glob(f"{OUT}/1133236216_target/imagedir_*")[0]
fn = "time_20151204035226.5_freq_98.56_pol_IQUV.fits"
def plane(sub, k=0):
    h = fits.getheader(f"{imdir}/{sub}/{fn}")
    return fits.getdata(f"{imdir}/{sub}/{fn}")[k, 0], h
img, h = plane("images"); mod, _ = plane("models"); res, _ = plane("residuals")
pix = abs(h["CDELT1"]) * 60                       # arcmin
n = img.shape[0]; half = 40                       # +-40 pixels = +-43.5 arcmin
sl = slice(n // 2 - half, n // 2 + half)
ext = [-half * pix, half * pix, -half * pix, half * pix]
fig, ax = plt.subplots(1, 3, figsize=(17, 5.4), constrained_layout=True)
for a, d, t, cm in ((ax[0], img, "image (what you see)", "inferno"), (ax[1], mod, "clean model: the components found (Jy per pixel)", "inferno"),
                    (ax[2], res, "residual: what is left (Jy/beam)", "RdBu_r")):
    dd = d[sl, sl]
    v = (np.nanmax(abs(dd)) if cm == "RdBu_r" else None)
    im = a.imshow(dd, origin="lower", extent=ext, cmap=cm, vmin=-v if v else None, vmax=v)
    fig.colorbar(im, ax=a, shrink=0.85)
    a.set_title(t); a.set_xlabel("arcmin (RA offset)"); a.set_ylabel("arcmin (Dec offset)")
    a.add_patch(plt.Circle((0, 0), 16, fill=False, color="c", lw=1, ls="--"))
ax[0].text(-40, 36, f"peak {np.nanmax(img):.0f} Jy/beam", color="w")
ax[2].text(-40, 36, f"residual range ±{np.nanmax(abs(res[sl, sl])):.1f} Jy/beam", color="k")
fig.suptitle("A2. Cleaning: the final 10 s Stokes I image at 98.56 MHz (03:52:26.5 UT, B8.4) = clean model blurred by the clean beam + residual.  Dashed: optical Sun (radius 16′)")
save(fig, "A2b_clean.svg")

fig, ax = plt.subplots(1, 4, figsize=(20, 5), constrained_layout=True)
pb = fits.getdata(glob.glob(f"{imdir}/pbcor_images/*98.56*.fits")[0])[:, 0]
I = pb[0][sl, sl]
for k, (a, name) in enumerate(zip(ax, "IQUV")):
    d = pb[k][sl, sl]
    if k == 0:
        im = a.imshow(d, origin="lower", extent=ext, cmap="inferno")
    else:
        v = np.nanmax(I) * 0.05
        im = a.imshow(d, origin="lower", extent=ext, cmap="RdBu_r", vmin=-v, vmax=v)
    fig.colorbar(im, ax=a, shrink=0.85, label="Jy/beam")
    a.set_title(f"Stokes {name}" + ("" if k == 0 else " (colour scale ±5 % of the I peak)"))
    a.add_patch(plt.Circle((0, 0), 16, fill=False, color="c", lw=1, ls="--"))
    a.set_xlabel("arcmin")
fig.suptitle("A5. The four Stokes images of the same 10 s at 98.56 MHz, after all calibration (B8). The quiet Sun is almost unpolarised: Q, U, V are a few % of I")
save(fig, "A5_stokes.svg")

# A7: calibration tables: Cen A bandpass per tile and fine channel; self-cal gains per snapshot --
def cparam(path):
    t = table(path, ack=False); g = t.getcol("CPARAM"); f = t.getcol("FLAG"); a = t.getcol("ANTENNA1"); tm = t.getcol("TIME"); t.close()
    amp = np.abs(g).astype(float); amp[f] = np.nan
    return amp, a, tm
W = glob.glob(f"{P}/work/{RUN}/20151204/*_target")[0]
fig, ax = plt.subplots(1, 3, figsize=(18, 5.6), constrained_layout=True, gridspec_kw={"width_ratios": [1, 1, 1.4]})
for a, ch in zip(ax[:2], (76, 77)):
    amp, ants, _ = cparam(glob.glob(f"{W}/calibrator_1133236576_ch_{ch}_t_*_round_2.bcal")[0])
    order = np.argsort(ants)
    cm = plt.get_cmap("viridis").copy(); cm.set_bad("0.85")
    im = a.imshow(amp[order, :, 0], aspect="auto", origin="lower", cmap=cm, vmin=0, vmax=np.nanpercentile(amp[..., 0], 99),
                  extent=[ch * 1.28 - 0.48, ch * 1.28 + 0.48, -0.5, len(order) - 0.5])
    fig.colorbar(im, ax=a, label="|gain| XX")
    a.set_xlabel("frequency (MHz), the 6 good fine channels"); a.set_ylabel("tile index")
    a.set_title(f"Cen A bandpass, coarse channel {ch} (B3.5)\ngrey = flagged (broken tile or no solution)")
amp, ants, tm = cparam(f"{OUT}/1133236216_target/caltables/selfcal_1133236216_ch_76.gcal")
from astropy.time import Time
ut = Time(tm / 86400, format="mjd").datetime
for ant in np.unique(ants)[:128]:
    m = ants == ant
    ax[2].plot(np.array(ut)[m], amp[m, 0, 0], "-", lw=0.6, alpha=0.5)
import matplotlib.dates as mdates
ax[2].xaxis.set_major_locator(mdates.MinuteLocator()); ax[2].xaxis.set_major_formatter(mdates.DateFormatter("%H:%M")); ax[2].set_xlabel("time (UT)")
ax[2].set_ylabel("|gain| XX, divided by the median (B5.3 step 5)")
ax[2].set_title("Intensity self-calibration, round 9, coarse channel 76:\none gain per tile at each of the 5 snapshots (one line per tile)")
fig.suptitle("A7. What a calibration table holds: one complex gain per tile, feed, and fine channel (bandpass) or time (gain). Shown: the amplitude")
save(fig, "A7_gains.svg")
