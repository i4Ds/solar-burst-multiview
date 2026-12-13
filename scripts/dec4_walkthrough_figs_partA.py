#!/usr/bin/env python3
"""Figures for docs/paircars-walkthrough-dec4.md, sections A4, A8, B1, B2.1, B2.2 and B2.3.

Writes SVG (real text) into figures/quiet2015/dec4_walkthrough/:
  A4_units.svg            final 97.28 MHz Stokes I image of the pipeline run, in Jy/beam and in brightness
                          temperature (Rayleigh-Jeans with the FITS restoring beam), plus a cut in both units.
                          From out/.../imagedir_*_iquv/final_hpcs/time_20151204035226.5_freq_97.28_*_HPC.fits
  A8_rfi_attenuation.svg  (a) raw spectra of the Sun and Cen A relative to their clean channels (DATA read
                          regardless of flags); (b) the Cen A bandpass before and after the attenuation
                          correction, from out/.../calibrators/caltables/*.bcal and *.bcal.att14.0
  B1_measurement_eq.svg   (a) schematic of V' = J_i V J_j^dagger; (b, c) the Cen A calibrator split
                          (work/.../calibrator_*_ch_76_*.ms): raw DATA, MODEL_DATA, CORRECTED_DATA
  B2_1_metafits.svg       tile positions and flags, dipole delays and header values of both metafits
  B2_2_ms.svg             what a row of the MS holds (one DATA cell of the raw Sun MS), the time coverage of
                          both MS, and the flag fraction per channel
  B2_3_raw_spectra.svg    raw short-baseline spectra of Sun and Cen A, and raw Sun amplitude against
                          baseline length compared with a 30' uniform disk and a 30' Gaussian
Input: P-AIRCARS-data/walkthrough/paircars (override with PAIRCARS_P), read only.
Run:  conda run -n solar-burst-multiview python scripts/dec4_walkthrough_figs_partA.py [A4 A8 B1 B2_1 B2_2 B2_3]
A PNG copy of each figure goes to $FIG_PNG_DIR if that is set (for inspection only).
"""
import glob
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams["svg.fonttype"] = "none"
plt.rcParams.update({"font.size": 9.5, "axes.titlesize": 10, "legend.fontsize": 8.5})
import numpy as np
from astropy.io import fits
from casacore.tables import table
from matplotlib.patches import Circle, Ellipse, FancyArrowPatch, FancyBboxPatch, Rectangle
from scipy.special import j1

from solarburst.config import REPO_ROOT

P = os.environ.get("PAIRCARS_P", str(REPO_ROOT.parent / "P-AIRCARS-data/walkthrough/paircars"))
SUN_MS = f"{P}/data/1133236216_ch76-77/1133236216_ch76-77.ms"
SUN_META = f"{P}/data/1133236216_ch76-77/1133236216.metafits"
CAL_MS = f"{P}/data/1133236576_ch76-77_rfiflag/1133236576_ch76-77.ms"
CAL_META = f"{P}/data/1133236576_ch76-77_rfiflag/1133236576.metafits"
PIPE_W = glob.glob(f"{P}/work/1133236216_ch76-77_keep/20151204/*_target")[0]
PIPE_O = f"{P}/out/1133236216_ch76-77_keep/20151204"
CALTAB = f"{PIPE_O}/calibrators/caltables"
IMDIR = glob.glob(f"{PIPE_O}/1133236216_target/imagedir_*_iquv")[0]
FIG = REPO_ROOT / "figures/quiet2015/dec4_walkthrough"
PNG = os.environ.get("FIG_PNG_DIR")

C = 299792458.0
KB = 1.380649e-23
NBL = 8256                       # rows per time step: 128 tiles, 8128 cross + 128 auto
BLUE, RED, GREY = "tab:blue", "tab:red", "0.55"
RFI_MHZ = (97.995, 98.155, 98.795, 98.955)       # channels flagged in the Cen A copy
EDGE_IDX = (0, 7, 8, 15)                          # edge channels dropped by P-AIRCARS


def save(fig, name):
    fig.savefig(FIG / f"{name}.svg", dpi=150, bbox_inches="tight")
    if PNG:
        os.makedirs(PNG, exist_ok=True)
        fig.savefig(f"{PNG}/{name}.png", dpi=110, bbox_inches="tight")
    plt.close(fig)
    print(FIG / f"{name}.svg")


def freqs(ms):
    t = table(ms + "/SPECTRAL_WINDOW", ack=False)
    f = t.getcol("CHAN_FREQ")[0] / 1e6
    t.close()
    return f


def read_step(t, i, cols=("DATA", "FLAG")):
    """One time step (8256 rows) of an MS with 0.5 s or 4 s steps; cross-correlations only."""
    r0 = int(i) * NBL
    a1 = t.getcol("ANTENNA1", r0, NBL)
    a2 = t.getcol("ANTENNA2", r0, NBL)
    s = a1 != a2
    uvw = t.getcol("UVW", r0, NBL)[s]
    out = {c: t.getcol(c, r0, NBL)[s] for c in cols}
    out["b"] = np.hypot(uvw[:, 0], uvw[:, 1])
    out["time"] = t.getcol("TIME", r0, 1)[0]
    return out


def stokes_i(d):
    return 0.5 * (d[..., 0] + d[..., 3])


# --------------------------------------------------------------------------- A4
def fig_a4():
    fn = glob.glob(f"{IMDIR}/final_hpcs/*freq_97.28*_HPC.fits")[0]
    h = fits.getheader(fn)
    img = fits.getdata(fn)[0, 0].astype(float)
    nu = h["CRVAL3"]
    lam = C / nu
    pix = h["CDELT1"]                                     # arcsec
    bmaj, bmin = h["BMAJ"] * 3600, h["BMIN"] * 3600       # arcsec
    omega = np.pi / (4 * np.log(2)) * np.radians(bmaj / 3600) * np.radians(bmin / 3600)   # sr
    k_tb = 1e-26 * lam ** 2 / (2 * KB * omega)            # K per (Jy/beam)
    tb = img * k_tb / 1e6                                 # MK
    ny, nx = img.shape
    x = (np.arange(nx) + 1 - h["CRPIX1"]) * pix + h["CRVAL1"]
    y = (np.arange(ny) + 1 - h["CRPIX2"]) * pix + h["CRVAL2"]
    X, Y = np.meshgrid(x, y)
    rsun = h["RSUN_OBS"]
    reg = np.hypot(X, Y) < 2 * rsun
    beam_px = omega / np.radians(pix / 3600) ** 2
    s_tot = img[reg].sum() / beam_px
    iy, ix = np.unravel_index(np.nanargmax(img), img.shape)

    fig = plt.figure(figsize=(12.5, 4.3))
    gs = fig.add_gridspec(1, 3, width_ratios=[1, 1, 1.15], wspace=0.55)
    half = 2.4 * rsun
    ext = [x[0] - pix / 2, x[-1] + pix / 2, y[0] - pix / 2, y[-1] + pix / 2]
    for k, (data, unit, cm) in enumerate(((img, "Jy/beam", "viridis"), (tb, "MK", "inferno"))):
        ax = fig.add_subplot(gs[k])
        im = ax.imshow(data, origin="lower", extent=ext, cmap=cm, vmin=0)
        ax.set_xlim(-half, half); ax.set_ylim(-half, half)
        ax.add_patch(Circle((0, 0), rsun, fill=False, ls="--", color="w", lw=1))
        ax.add_patch(Ellipse((-half + 1.3 * bmaj / 2 + 150, -half + 1.3 * bmaj / 2 + 150), bmin, bmaj,
                             angle=h["BPA"], fc="none", ec="w", lw=1.2))
        ax.text(-half + 150, -half + 1.3 * bmaj + 250, "beam (PSF)", color="w", fontsize=8.5)
        ax.axhline(y[iy], color="w", lw=0.6, ls=":")
        ax.set_xlabel("Solar X (arcsec)")
        ax.set_xticks([-2000, 0, 2000])
        if k == 0:
            ax.set_ylabel("Solar Y (arcsec)")
        cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.03)
        cb.set_label(unit)
        if k == 0:
            ax.set_title(f"Flux density per beam\npeak {img[iy, ix]:.0f} Jy/beam, total {s_tot / 1e3:.1f} kJy")
        else:
            ax.set_title(f"Brightness temperature T_B\npeak {tb[iy, ix]:.2f} MK")
    ax = fig.add_subplot(gs[2])
    ax.plot(x, img[iy], color=BLUE, lw=1.8)
    ax.set_xlim(-half, half)
    ax.set_xlabel("Solar X (arcsec), along the dotted line")
    ax.set_ylabel("Jy/beam", color=BLUE)
    ax.axvspan(-rsun, rsun, color="0.9", zorder=0)
    ax.text(0, 0.03 * np.nanmax(img[iy]), "optical disk", ha="center", fontsize=8.5, color="0.35")
    ax.set_ylim(-0.03 * np.nanmax(img[iy]), 1.5 * np.nanmax(img[iy]))
    ax2 = ax.twinx()
    ax2.set_ylim(np.array(ax.get_ylim()) * k_tb / 1e6)
    ax2.set_ylabel("T_B (MK)", color="tab:orange")
    ax.set_title("Cut through the peak: the same curve,\ntwo axes")
    ax.text(0.03, 0.97, f"T_B = S λ² / (2 k Ω)\nλ = {lam:.2f} m, Ω = beam area\n"
            f"= {omega:.2e} sr ({bmaj:.0f}″ × {bmin:.0f}″)\n1 Jy/beam ↔ {k_tb:.0f} K\n"
            f"1 Jy = 10⁻²⁶ W m⁻² Hz⁻¹",
            transform=ax.transAxes, va="top", fontsize=8.5,
            bbox=dict(fc="w", ec="0.7", alpha=0.9))
    fig.suptitle(f"A4. One image, two units: the quiet Sun at {nu / 1e6:.2f} MHz, 4 Dec 2015 03:52:22–03:52:31 UT "
                 "(final P-AIRCARS image, Stokes I)", y=1.02)
    save(fig, "A4_units")
    print(f"  A4: peak {img[iy, ix]:.1f} Jy/beam = {tb[iy, ix]:.3f} MK; total in 2 Rsun {s_tot:.0f} Jy; "
          f"{k_tb:.1f} K per Jy/beam; beam {bmaj:.0f}x{bmin:.0f} arcsec")


# --------------------------------------------------------------------------- A8
def median_spectrum(ms, steps, lo=None, hi=None):
    """Median |(XX+YY)/2| per channel and time step over all cross-correlations, DATA read regardless of flags."""
    t = table(ms, ack=False)
    out = []
    for i in steps:
        r = read_step(t, i, ("DATA",))
        s = np.ones(len(r["b"]), bool)
        if lo is not None:
            s = (r["b"] > lo) & (r["b"] < hi)
        out.append(np.median(np.abs(stokes_i(r["DATA"][s])), axis=0))
    t.close()
    return np.array(out)


def fig_a8():
    f = freqs(SUN_MS)
    clean = np.array([i not in EDGE_IDX and not np.isclose(f[i], RFI_MHZ, atol=0.01).any() and i not in (4, 12)
                      for i in range(16)])
    t = table(CAL_MS, ack=False); ncal = t.nrows() // NBL; t.close()
    spec_cal = median_spectrum(CAL_MS, range(1, ncal - 1))
    spec_sun = median_spectrum(SUN_MS, np.linspace(2, 579, 40).astype(int))
    rc = np.median(spec_cal, 0) / np.median(np.median(spec_cal, 0)[clean])
    rs = np.median(spec_sun, 0) / np.median(np.median(spec_sun, 0)[clean])
    rc_max = (spec_cal / np.median(spec_cal[:, clean], 1, keepdims=True)).max(0)

    fig = plt.figure(figsize=(12.5, 4.4))
    gs = fig.add_gridspec(1, 3, width_ratios=[1.35, 0.75, 1.0], wspace=0.38)
    ax = fig.add_subplot(gs[0])
    for fr in RFI_MHZ:
        ax.axvspan(fr - 0.08, fr + 0.08, color=RED, alpha=0.12, lw=0)
    ax.text(98.47, 45, "red bands: flagged in Cen A", color=RED, ha="center", fontsize=8.5)
    ax.plot(f, rs, "o-", color="tab:orange", ms=4, label="Sun (1133236216), median over 296 s")
    ax.plot(f, rc, "s-", color=BLUE, ms=4, label="Cen A (1133236576), median over 112 s")
    ax.plot(f, rc_max, "v", color=BLUE, ms=6, mfc="none", label="Cen A, highest single 4 s step")
    ax.axvline(97.92, color="k", lw=0.8, ls=":")
    ax.text(97.3, 0.35, "coarse ch. 76", ha="center"); ax.text(98.56, 0.35, "coarse ch. 77", ha="center")
    ax.set_yscale("log"); ax.set_ylim(0.1, 80)
    ax.set_xlabel("frequency (MHz); all inside the FM radio band 87.5–108 MHz")
    ax.set_ylabel("raw amplitude / median of clean channels")
    ax.set_title("(a) Interference: raw spectra, all baselines, flags ignored")
    ax.legend(loc="lower left", fontsize=8)

    # (b) attenuation schematic with the numbers from the metafits
    att_s, att_c = fits.getheader(SUN_META)["ATTEN_DB"], fits.getheader(CAL_META)["ATTEN_DB"]
    ax = fig.add_subplot(gs[1])
    ax.bar([0, 1], [att_s, att_c], color=["tab:orange", BLUE], width=0.6)
    for xx, v in ((0, att_s), (1, att_c)):
        ax.text(xx, v + 0.3, f"{v:.0f} dB", ha="center", fontsize=10)
    ax.set_xticks([0, 1], ["Sun", "Cen A"])
    ax.set_ylabel("receiver attenuation ATTEN_DB (dB)")
    ax.set_ylim(0, 18)
    d = att_s - att_c
    ax.annotate("", xy=(0.5, att_s), xytext=(0.5, att_c), arrowprops=dict(arrowstyle="<->"))
    ax.text(0.55, (att_s + att_c) / 2, f"{d:.0f} dB\n= ×{10 ** (d / 10):.1f} in power\n"
            f"= ×{10 ** (d / 20):.2f} per tile\n   (voltage)", fontsize=8.5, va="center")
    ax.set_title("(b) From the two metafits")

    # (c) bandpass amplitudes before / after the correction (data)
    ax = fig.add_subplot(gs[2])
    for c, col in ((76, BLUE), (77, RED)):
        a = table(f"{CALTAB}/calibrator_1133236576_ch_{c}.bcal", ack=False)
        b = table(f"{CALTAB}/calibrator_1133236576_ch_{c}.bcal.att14.0", ack=False)
        ga, gb = np.abs(a.getcol("CPARAM")), np.abs(b.getcol("CPARAM"))
        fl = a.getcol("FLAG") | b.getcol("FLAG")
        a.close(); b.close()
        ax.plot(ga[~fl], gb[~fl], ".", ms=2.5, color=col, alpha=0.6, rasterized=True,
                label=f"ch {c}: {np.sum(~fl)} gains, ratio {np.median(gb[~fl] / ga[~fl]):.4f}")
    lim = np.array([0, 1.05 * max(ax.get_xlim()[1], 1)])
    ax.plot(lim, lim, "k:", lw=0.8, label="1:1")
    ax.plot(lim, lim * 10 ** (-d / 20), "k-", lw=0.8, label=f"slope 10^(−{d:.0f}/20) = {10 ** (-d / 20):.4f}")
    ax.set_xlim(lim); ax.set_ylim(lim)
    ax.set_xlabel("|gain| from Cen A (.bcal)")
    ax.set_ylabel("|gain| applied to the Sun (.bcal.att14.0)")
    ax.set_title("(c) The Cen A bandpass, scaled for the Sun")
    ax.legend(fontsize=8, loc="upper left")
    fig.suptitle("A8. Interference and receiver attenuation, 4 Dec 2015, coarse channels 76–77", y=1.0)
    save(fig, "A8_rfi_attenuation")
    print("  A8: Cen A median/clean per channel", np.round(rc, 2).tolist())
    print("      Cen A max/clean per channel", np.round(rc_max, 1).tolist())
    print("      Sun median/clean per channel", np.round(rs, 2).tolist())


# --------------------------------------------------------------------------- B1
def fig_b1():
    ms = glob.glob(f"{PIPE_W}/calibrator_1133236576_ch_76_t_*.ms")[0]
    t = table(ms, ack=False)
    a1, a2 = t.getcol("ANTENNA1"), t.getcol("ANTENNA2")
    s = a1 != a2
    uvw = t.getcol("UVW")[s]
    D, M, Cd = (t.getcol(c)[s] for c in ("DATA", "MODEL_DATA", "CORRECTED_DATA"))
    fl = t.getcol("FLAG")[s]
    t.close()
    f = freqs(ms)
    b = np.hypot(uvw[:, 0], uvw[:, 1])
    ch, corr = 2, 0                                       # 97.195 MHz, XX
    ok = ~fl[:, ch, corr]
    rng = np.random.default_rng(1)
    pick = rng.choice(np.flatnonzero(ok), size=min(6000, ok.sum()), replace=False)
    raw, mod, cor = (np.abs(X[pick, ch, corr]) for X in (D, M, Cd))

    fig = plt.figure(figsize=(13, 4.6))
    gs = fig.add_gridspec(1, 3, width_ratios=[1.25, 1, 1], wspace=0.33)
    # (a) schematic
    ax = fig.add_subplot(gs[0]); ax.set_axis_off(); ax.set_xlim(0, 10); ax.set_ylim(0, 10)

    def box(x, y, w, hh, txt, fc):
        ax.add_patch(FancyBboxPatch((x, y), w, hh, boxstyle="round,pad=0.08", fc=fc, ec="0.3"))
        ax.text(x + w / 2, y + hh / 2, txt, ha="center", va="center", fontsize=9)

    def arrow(p, q):
        ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=12, color="0.25"))

    box(3.3, 8.7, 3.4, 1.0, "sky: true visibility\nVᵢⱼ (Jy)", "#fff3c4")
    box(0.1, 6.3, 3.0, 1.1, "tile i\nJones matrix Jᵢ", "#dbe9f6")
    box(6.9, 6.3, 3.0, 1.1, "tile j\nJones matrix Jⱼ", "#dbe9f6")
    box(3.3, 4.4, 3.4, 0.9, "correlator", "#eeeeee")
    box(1.4, 2.4, 7.2, 1.2, "measured: V′ᵢⱼ = Jᵢ Vᵢⱼ Jⱼ† + noise\n(DATA column, correlator units)", "#f6dbdb")
    arrow((4.4, 8.7), (2.0, 7.5)); arrow((5.6, 8.7), (8.0, 7.5))
    arrow((1.6, 6.3), (3.9, 5.4)); arrow((8.4, 6.3), (6.1, 5.4)); arrow((5, 4.4), (5, 3.7))
    ax.text(5, 1.6, "each J = G · B · Kcross · D · E", ha="center", va="center", fontsize=9.5)
    ax.text(5, 0.55, "G gain (time)   B bandpass (frequency)   Kcross X–Y phase\n"
            "D beam error, leakage   E primary beam", ha="center", va="center", fontsize=8.5, color="0.2")
    ax.text(5, 7.0, "2 × 2 matrices:\nX and Y signals", ha="center", va="center", fontsize=8.5, color="0.3")
    ax.set_title("(a) The measurement equation (schematic, no data)")

    # (b) amplitude vs baseline length
    ax = fig.add_subplot(gs[1])
    ax.plot(b[pick], raw, ".", ms=2, color="0.6", label="raw DATA (correlator units)", rasterized=True)
    ax.plot(b[pick], mod, ".", ms=2, color="tab:green", label="MODEL_DATA: sky model V (Jy)", rasterized=True)
    ax.plot(b[pick], cor, ".", ms=2, color=BLUE, alpha=0.5, label="CORRECTED_DATA = J⁻¹ V′ J⁻† (Jy)", rasterized=True)
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("baseline length (m)"); ax.set_ylabel("|V|, XX")
    ax.set_title(f"(b) Cen A, {f[ch]:.2f} MHz, XX, 12 s steps")
    ax.axvspan(ax.get_xlim()[0], 112, color="0.9", zorder=0)
    ax.text(25, 30, "< 112 m: outside\nthe model's range,\nnot used", ha="center", va="center", fontsize=8)
    ax.legend(markerscale=5, fontsize=8, loc="lower left")
    # (c) raw vs model, corrected vs model
    ax = fig.add_subplot(gs[2])
    use = b[pick] > 112
    raw, mod, cor = raw[use], mod[use], cor[use]
    ax.plot(mod, raw, ".", ms=2, color="0.6", label="raw DATA", rasterized=True)
    ax.plot(mod, cor, ".", ms=2, color=BLUE, alpha=0.5, label="CORRECTED_DATA", rasterized=True)
    lo, hi = np.percentile(mod, 0.5), np.percentile(mod, 99.8)
    ax.plot([lo, hi], [lo, hi], "k-", lw=1, label="corrected = model")
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("|model| (Jy)"); ax.set_ylabel("|V|")
    r_raw = np.median(raw / mod); r_cor = np.median(cor / mod)
    sc_raw = np.std(np.log10(raw / mod)); sc_cor = np.std(np.log10(cor / mod))
    ax.set_title("(c) Baselines > 112 m against the model")
    ax.text(0.97, 0.03, f"median |V|/|model|:\nraw {r_raw:.2f} (scatter ×{10 ** sc_raw:.2f})\n"
            f"corrected {r_cor:.2f} (scatter ×{10 ** sc_cor:.2f})",
            transform=ax.transAxes, ha="right", va="bottom", fontsize=8.5, bbox=dict(fc="w", ec="0.7"))
    ax.legend(markerscale=5, fontsize=8, loc="upper left")
    fig.suptitle("B1. What calibration has to undo: each tile's Jones matrix J between the true sky and the data",
                 y=1.01)
    save(fig, "B1_measurement_eq")
    print(f"  B1: ch {f[ch]:.3f} MHz XX, {ok.sum()} unflagged, median raw/model {r_raw:.3f} (log-sd {sc_raw:.3f}), "
          f"corrected/model {r_cor:.3f} (log-sd {sc_cor:.3f}); baselines {b[ok].min():.0f}-{b[ok].max():.0f} m")
    for lo_, hi_ in ((0, 112), (112, 300), (300, 1000), (1000, 4000)):
        m_ = ok & (b > lo_) & (b < hi_)
        if m_.any():
            print(f"      {lo_}-{hi_} m: n={m_.sum()} corr/model {np.median(np.abs(Cd[m_, ch, corr]) / np.abs(M[m_, ch, corr])):.2f}")


# --------------------------------------------------------------------------- B2.1
def fig_b2_1():
    hs, hc = fits.getheader(SUN_META), fits.getheader(CAL_META)
    ts, tc = fits.getdata(SUN_META, 1), fits.getdata(CAL_META, 1)
    xx = ts["Pol"] == "X"
    names = ts["TileName"][xx]
    east, north = ts["East"][xx], ts["North"][xx]
    bad_s = set(ts["TileName"][ts["Flag"] == 1]); bad_c = set(tc["TileName"][tc["Flag"] == 1])

    fig = plt.figure(figsize=(14, 5.4))
    gs = fig.add_gridspec(2, 4, width_ratios=[1.3, 0.75, 0.55, 1.45], height_ratios=[1, 1], wspace=0.32, hspace=0.45)
    ax = fig.add_subplot(gs[:, 0])
    ok = np.array([n not in bad_c for n in names])
    ax.plot(east[ok], north[ok], "o", ms=4, color="0.6", label=f"good in both ({ok.sum()} tiles)")
    both = np.array([n in bad_s and n in bad_c for n in names])
    only = np.array([n in bad_c and n not in bad_s for n in names])
    ax.plot(east[both], north[both], "s", ms=6, color=RED, label=f"flagged in both metafits ({both.sum()})")
    ax.plot(east[only], north[only], "D", ms=7, color="tab:orange", label="flagged in Cen A only (Tile153)")
    for e, n, nm in zip(east[both | only], north[both | only], names[both | only]):
        ax.annotate(nm.replace("Tile", ""), (e, n), xytext=(4, 3), textcoords="offset points", fontsize=8.5)
    ax.set_aspect("equal"); ax.set_xlabel("East (m)"); ax.set_ylabel("North (m)")
    ax.set_title("(a) TILEDATA: tile positions and the Flag column")
    ax.set_ylim(-1150, 2350)
    ax.legend(fontsize=8, loc="upper left")
    ce, cn = np.median(east), np.median(north)
    ax.add_patch(Rectangle((ce - 150, cn - 150), 300, 300, fill=False, ec="0.3", lw=0.8))
    ax.text(ce + 160, cn + 160, "(b)", fontsize=8.5)
    ins = fig.add_subplot(gs[0, 1])
    ins.plot(east[ok], north[ok], "o", ms=2.5, color="0.6")
    ins.plot(east[both], north[both], "s", ms=4, color=RED); ins.plot(east[only], north[only], "D", ms=4, color="tab:orange")
    ins.set_xlim(ce - 150, ce + 150); ins.set_ylim(cn - 150, cn + 150); ins.set_aspect("equal")
    ins.set_xlabel("East (m)"); ins.set_ylabel("North (m)")
    ins.set_title("(b) Zoom on the dense core\n(300 m × 300 m box in a)", fontsize=9)

    for k, (h, nm) in enumerate(((hs, "Sun"), (hc, "Cen A"))):
        ax = fig.add_subplot(gs[k, 2])
        dl = np.array([int(v) for v in h["DELAYS"].split(",")]).reshape(4, 4)
        ax.imshow(dl, cmap="Greens", vmin=0, vmax=30)
        for (i, j), v in np.ndenumerate(dl):
            ax.text(j, i, str(v), ha="center", va="center", fontsize=9)
        ax.set_xticks([]); ax.set_yticks([])
        ax.set_title(f"({'c' if k == 0 else 'd'}) {nm}: DELAYS\nalt {h['ALTITUDE']:.1f}°, az {h['AZIMUTH']:.0f}°",
                     fontsize=9)
    ax = fig.add_subplot(gs[:, 3]); ax.set_axis_off()
    rows = [("", "Sun", "Cen A"),
            ("obsid", "1133236216", "1133236576"),
            ("DATE-OBS (UT)", hs["DATE-OBS"][11:], hc["DATE-OBS"][11:]),
            ("EXPOSURE (s)", hs["EXPOSURE"], hc["EXPOSURE"]),
            ("ATTEN_DB (dB)", hs["ATTEN_DB"], hc["ATTEN_DB"]),
            ("INTTIME (s)", hs["INTTIME"], hc["INTTIME"]),
            ("FINECHAN (kHz)", hs["FINECHAN"], hc["FINECHAN"]),
            ("QUACKTIM (s)", hs["QUACKTIM"], hc["QUACKTIM"]),
            ("CALIBRAT", hs["CALIBRAT"], hc["CALIBRAT"]),
            ("flagged tiles", len(bad_s), len(bad_c)),
            ("coarse channels", "24 (62–188)", "same")]
    tab = ax.table(cellText=[[str(c) for c in r] for r in rows[1:]], colLabels=rows[0], loc="center",
                   cellLoc="left", colWidths=[0.4, 0.3, 0.3])
    tab.auto_set_font_size(False); tab.set_fontsize(9); tab.scale(1, 1.45)
    for (r, c), cell in tab.get_celld().items():
        if r in (4,) and c > 0:
            cell.set_facecolor("#fde2c4")
        if r == 9 and c > 0:
            cell.set_facecolor("#f8d0d0")
    ax.set_title("(e) Header values (PRIMARY HDU)")
    ax.text(0.0, 0.08, "ATTEN_DB sets the flux scale (B3.6).\nFINECHAN is the correlator's 40 kHz;\n"
            "the MS holds 160 kHz after averaging.\nThe 16 DELAYS steer the tile's beam: one per dipole\n"
            "(4 × 4 grid), in steps of the beamformer delay.",
            transform=ax.transAxes, fontsize=8.5, va="top")
    axn = fig.add_subplot(gs[1, 1]); axn.set_axis_off()
    axn.text(0, 0.9, f"{len(names)} tiles, 2 inputs (X, Y) each:\n{len(ts)} rows in TILEDATA.\n"
             "Flag = 1 on both inputs\nmarks a broken tile.", fontsize=8.5, va="top")
    fig.suptitle("B2.1. The two metafits files: what P-AIRCARS reads from them", y=1.0)
    save(fig, "B2_1_metafits")
    print("  B2.1: bad Sun", sorted(bad_s), "\n        bad CenA only", sorted(bad_c - bad_s))


# --------------------------------------------------------------------------- B2.2
def ms_overview(ms):
    t = table(ms, ack=False)
    n = t.nrows()
    tim = np.unique(t.getcol("TIME"))
    nchunk = n // NBL
    flc = np.zeros(16); frac_t = []
    for i in range(nchunk):
        fl = t.getcol("FLAG", i * NBL, NBL)
        flc += fl.mean(axis=(0, 2)); frac_t.append(fl.mean())
    t.close()
    return dict(n=n, times=tim, flag_chan=flc / nchunk, flag_t=np.array(frac_t))


def fig_b2_2():
    f = freqs(SUN_MS)
    sun, cal = ms_overview(SUN_MS), ms_overview(CAL_MS)
    t = table(SUN_MS, ack=False)
    r = read_step(t, 100, ("DATA", "FLAG", "ANTENNA1", "ANTENNA2"))
    t.close()
    good = ~r["FLAG"].any(axis=(1, 2))
    k = np.flatnonzero(good & (r["b"] > 30) & (r["b"] < 40))[0]
    cell = np.abs(r["DATA"][k])
    t0 = min(sun["times"][0], cal["times"][0])

    fig = plt.figure(figsize=(13, 4.8))
    gs = fig.add_gridspec(2, 3, width_ratios=[1.05, 1.25, 1.1], height_ratios=[1, 1], wspace=0.38, hspace=0.6)
    ax = fig.add_subplot(gs[:, 0])
    im = ax.imshow(cell, aspect="auto", cmap="viridis", origin="upper")
    ax.set_xticks(range(4), ["XX", "XY", "YX", "YY"])
    ax.set_yticks(range(16), [f"{v:.2f}" for v in f], fontsize=8)
    ax.set_ylabel("channel (MHz)")
    a1, a2 = r["ANTENNA1"][k], r["ANTENNA2"][k]
    ax.set_title(f"(a) One DATA cell of the Sun MS:\nrow = tiles {a1}–{a2} ({r['b'][k]:.0f} m), one 0.5 s step\n"
                 "16 channels × 4 correlations", fontsize=9)
    fig.colorbar(im, ax=ax, fraction=0.06, pad=0.03).set_label("|V| (correlator units)")

    ax = fig.add_subplot(gs[0, 1])
    for k_, (d, nm, col, y) in enumerate(((sun, "Sun 1133236216", "tab:orange", 1), (cal, "Cen A 1133236576", BLUE, 0))):
        tt = (d["times"] - t0) / 60
        ax.vlines(tt, y - 0.35, y + 0.35, color=col, lw=0.4, rasterized=True)
        ax.text(tt[-1] + 0.15, y, f"{nm}\n{len(tt)} steps × {np.median(np.diff(d['times'])):.1f} s",
                va="center", fontsize=8.5)
    ax.set_ylim(-0.7, 1.7); ax.set_yticks([]); ax.set_xlim(-0.2, 11.5)
    ax.set_xlabel("minutes after 03:50:00 UT")
    ax.set_title("(b) Time steps in the two MS (one line each)")

    ax = fig.add_subplot(gs[1, 1])
    ax.set_axis_off()
    txt = (f"Sun MS: {sun['n']:,} rows\n   = {len(sun['times'])} time steps × {NBL} rows\n"
           f"Cen A MS: {cal['n']:,} rows\n   = {len(cal['times'])} time steps × {NBL} rows\n"
           f"{NBL} = 8128 tile pairs + 128 autocorrelations\n"
           "Columns: DATA, FLAG, UVW, TIME, ANTENNA1/2, WEIGHT …\n"
           "Calibration adds MODEL_DATA, CORRECTED_DATA (B1).")
    ax.text(0, 1, txt, va="top", fontsize=8.8)
    ax.set_title("(c) Table shape", loc="left")

    ax = fig.add_subplot(gs[:, 2])
    w = 0.07
    ax.bar(f - w / 2, 100 * sun["flag_chan"], w, color="tab:orange", label="Sun (raw, archive flags)")
    ax.bar(f + w / 2, 100 * cal["flag_chan"], w, color=BLUE, label="Cen A (our copy, 4 channels flagged)")
    ax.axvline(97.92, color="k", lw=0.8, ls=":")
    ax.set_xlabel("channel (MHz)"); ax.set_ylabel("flagged (%)")
    ax.set_ylim(0, 110)
    ax.set_title("(d) Flagged fraction per channel")
    ax.legend(fontsize=8, loc="upper left")
    fig.suptitle("B2.2. The two measurement sets, coarse channels 76–77 (97.28 and 98.56 MHz)", y=1.07)
    save(fig, "B2_2_ms")
    print(f"  B2.2: Sun {sun['n']} rows {len(sun['times'])} steps, flag {100 * sun['flag_chan'].mean():.1f} %, per chan",
          np.round(100 * sun["flag_chan"], 1).tolist())
    print(f"        CenA {cal['n']} rows {len(cal['times'])} steps, per chan", np.round(100 * cal["flag_chan"], 1).tolist())


# --------------------------------------------------------------------------- B2.3
def fig_b2_3():
    f = freqs(SUN_MS)
    lam77 = C / 98.56e6
    sel77 = np.arange(9, 15)                              # non-edge channels of coarse channel 77
    steps = np.linspace(10, 570, 30).astype(int)
    t = table(SUN_MS, ack=False)
    B, A, N = [], [], []
    spec_sun = []
    for i in steps:
        r0 = read_step(t, i); r1 = read_step(t, i + 1)
        I0, I1 = stokes_i(r0["DATA"]), stokes_i(r1["DATA"])
        fl = r0["FLAG"].any(2) | r1["FLAG"].any(2)
        a = np.where(fl, np.nan, np.abs(I0))
        nn = np.where(fl, np.nan, np.abs(I0 - I1) / np.sqrt(2))
        B.append(r0["b"]); A.append(np.nanmean(a[:, sel77], 1)); N.append(np.nanmean(nn[:, sel77], 1))
        s = (r0["b"] > 10) & (r0["b"] < 100)
        spec_sun.append(np.nanmedian(a[s], 0))
    t.close()
    B, A, N = np.concatenate(B), np.concatenate(A), np.concatenate(N)
    spec_sun = np.nanmedian(spec_sun, 0)
    tc = table(CAL_MS, ack=False); ncal = tc.nrows() // NBL
    spec_cal = []
    for i in range(1, ncal - 1):
        r = read_step(tc, i)
        s = (r["b"] > 10) & (r["b"] < 100)
        a = np.where(r["FLAG"].any(2), np.nan, np.abs(stokes_i(r["DATA"])))
        spec_cal.append(np.nanmedian(a[s], 0))
    tc.close()
    spec_cal = np.nanmedian(spec_cal, 0)

    edges = np.logspace(np.log10(8), np.log10(3000), 36)
    xc, med, p16, p84, noise = [], [], [], [], []
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (B >= lo) & (B < hi) & np.isfinite(A)
        if m.sum() < 30:
            continue
        xc.append(np.sqrt(lo * hi)); med.append(np.median(A[m]))
        p16.append(np.percentile(A[m], 16)); p84.append(np.percentile(A[m], 84)); noise.append(np.median(N[m]))
    xc, med, p16, p84, noise = map(np.array, (xc, med, p16, p84, noise))
    norm = np.median(A[(B > 10) & (B < 30) & np.isfinite(A)])

    theta = np.radians(30 / 60)
    bb = np.logspace(np.log10(8), np.log10(3000), 400)
    q = bb / lam77
    xdisk = np.pi * theta * q
    disk = np.abs(2 * j1(xdisk) / xdisk)
    gauss = np.exp(-(np.pi * theta * q) ** 2 / (4 * np.log(2)))
    # best-fitting Gaussian FWHM, amplitude free, bins between 10 and 300 m (measured well above noise there)
    fit = (xc > 10) & (xc < 300)
    best = None
    for fw in np.linspace(15, 80, 651):
        g = np.exp(-(np.pi * np.radians(fw / 60) * xc[fit] / lam77) ** 2 / (4 * np.log(2)))
        amp = np.sum(g * med[fit]) / np.sum(g * g)
        res = np.sum((np.log(med[fit]) - np.log(amp * g)) ** 2)
        if best is None or res < best[0]:
            best = (res, fw, amp)
    _, fw_best, amp_best = best
    bestd = None
    for dd in np.linspace(15, 80, 651):
        xx_ = np.pi * np.radians(dd / 60) * xc[fit] / lam77
        g = np.abs(2 * j1(xx_) / xx_)
        amp = np.sum(g * med[fit]) / np.sum(g * g)
        res = np.sum((np.log(med[fit]) - np.log(np.maximum(amp * g, 1e-6))) ** 2)
        if bestd is None or res < bestd[0]:
            bestd = (res, dd, amp)
    _, d_best, ampd_best = bestd
    xdb = np.pi * np.radians(d_best / 60) * q
    dbest = ampd_best / norm * np.abs(2 * j1(xdb) / xdb)
    gbest = amp_best / norm * np.exp(-(np.pi * np.radians(fw_best / 60) * q) ** 2 / (4 * np.log(2)))

    fig = plt.figure(figsize=(15, 4.6))
    gs = fig.add_gridspec(1, 3, width_ratios=[0.85, 0.85, 1.5], wspace=0.33)
    for k, (spec, nm) in enumerate(((spec_sun, "Sun, 30 steps of 0.5 s"), (spec_cal, f"Cen A, {ncal - 2} steps of 4 s"))):
        ax = fig.add_subplot(gs[k])
        ax.plot(f, spec, "o-", color="k", ms=4)
        ax.axvspan(96.64, 97.92, color=BLUE, alpha=0.1); ax.axvspan(97.92, 99.2, color=RED, alpha=0.1)
        for i in EDGE_IDX:
            ax.plot(f[i], spec[i], "o", color=GREY, ms=6)
        ax.set_xlabel("frequency (MHz)")
        ax.set_ylabel("median raw |(XX+YY)/2| (correlator units)")
        ax.set_title(f"({'ab'[k]}) {nm}\n10–100 m baselines, unflagged")
        ax.set_ylim(0, 1.15 * np.nanmax(spec))
        ax.text(97.28, 0.05 * np.nanmax(spec), "ch 76", ha="center", color=BLUE)
        ax.text(98.56, 0.05 * np.nanmax(spec), "ch 77", ha="center", color=RED)
    ax.text(0.5, 0.45, "grey: edge channels (dropped later)\ngaps: flagged interference",
            transform=ax.transAxes, ha="center", va="top", fontsize=8)
    ax = fig.add_subplot(gs[2])
    ax.fill_between(xc, p16 / norm, p84 / norm, color="tab:orange", alpha=0.25, lw=0,
                    label="Sun, measured: 16–84 % of baselines")
    ax.plot(xc, med / norm, "o-", color="tab:orange", ms=4, label="Sun, measured: median")
    ax.plot(xc, noise / norm, "--", color="0.4", label="noise level (difference of\nconsecutive 0.5 s steps)")
    ax.plot(bb, disk, color=BLUE, lw=1.4, label="uniform disk, 30′ (textbook)")
    ax.plot(bb, gauss, color="tab:green", lw=1.4, label="Gaussian, 30′ FWHM (textbook)")
    ax.plot(bb, gbest, color="k", lw=1, ls=":", label=f"Gaussian fitted to 10–300 m: FWHM {fw_best:.0f}′")
    ax.plot(bb, dbest, color="k", lw=1, ls="-.", label=f"uniform disk fitted to 10–300 m: {d_best:.0f}′")
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlim(8, 3000); ax.set_ylim(1e-2, 2.5)
    ax.set_xlabel("baseline length (m)")
    ax.set_ylabel("raw amplitude / median on 10–30 m")
    sec = ax.secondary_xaxis("top", functions=(lambda x: x / lam77, lambda x: x * lam77))
    sec.set_xlabel("baseline (wavelengths at 98.56 MHz)")
    ax.axvspan(10, 100, color="0.92", zorder=0)
    ax.text(31, 0.015, "baselines used\nin (a, b)", ha="center", fontsize=8)
    ax.set_title("(c) The Sun is resolved: raw Sun amplitude against baseline length,\n6 inner channels of coarse ch. 77, 30 steps", fontsize=9.5)
    ax.legend(fontsize=8, loc="upper left", bbox_to_anchor=(1.02, 1.0))
    fig.suptitle("B2.3. Raw data before calibration, Sun 1133236216 and Cen A 1133236576", y=1.1)
    save(fig, "B2_3_raw_spectra")
    print("  B2.3: Sun spec", np.round(spec_sun, 1).tolist(), "\n        CenA spec", np.round(spec_cal, 1).tolist())
    for xx_, m_, n_ in zip(xc, med / norm, noise / norm):
        print(f"        {xx_:7.1f} m  {m_:.3f}  noise {n_:.3f}")
    print(f"        best Gaussian FWHM {fw_best:.1f} arcmin, amp/norm {amp_best / norm:.3f}; "
          f"disk {d_best:.1f} arcmin amp/norm {ampd_best / norm:.3f}; resid {best[0]:.3f} vs {bestd[0]:.3f}")
    for v in (0.5,):
        i = np.flatnonzero(med / norm < v)
        print("        measured falls below", v, "at", xc[i[0]] if len(i) else None, "m")


FIGS = {"A4": fig_a4, "A8": fig_a8, "B1": fig_b1, "B2_1": fig_b2_1, "B2_2": fig_b2_2, "B2_3": fig_b2_3}

if __name__ == "__main__":
    FIG.mkdir(parents=True, exist_ok=True)
    for key in (sys.argv[1:] or FIGS):
        FIGS[key]()
