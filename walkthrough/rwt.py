"""Helpers for the rapthor walkthrough notebook (3 December 2015, coarse channel 84, run raw_A5).

Reading and plotting only. The data bundle (data/rapthor_walkthrough/) holds copies of
  raw/   6 time steps of the Sun scan and of 3C444 (raw, coarse channels 84-85) and of the
         calibrated Sun data that rapthor starts from, with the two metafits files,
  prep/  our DP3 sky model and gain solutions for 3C444,
  run/   the rapthor run raw_A5: solutions, sky models, images and logs of every round,
  extra/ the same run before the attenuation correction, and the patch layout of the
         direction-dependent test raw_B.
Every figure function returns the figure and, if `out` is given, saves it as SVG.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from astropy.io import fits
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch, Rectangle

plt.rcParams["svg.fonttype"] = "none"   # real text in SVG: stays sharp when zoomed

REPO = Path(__file__).resolve().parents[1]
B = Path(os.environ.get("RAPTHOR_WT_DATA", REPO / "data" / "rapthor_walkthrough"))
# Measurement sets: 6 time steps from the middle of each scan (cut on calculon with DP3; the
# full files are 2.1 GB and 0.8 GB).
SUN_RAW = B / "raw/sun_raw_6steps.ms"              # Sun, 2 s, 80 kHz, coarse channels 84-85, raw
CAL_RAW = B / "raw/3c444_raw_6steps.ms"            # 3C444, 2 s, 80 kHz, coarse channels 84-85, raw
SUN_CAL = B / "raw/sun_calibrated_6steps.ms"       # Sun, channel 84, 160 kHz: what rapthor starts from
SUN_META = B / "raw/1133149192.metafits"
CAL_META = B / "raw/1133161488.metafits"
SKY_3C444 = B / "prep/3c444_ggsm.skymodel"
SOL_3C444 = B / "prep/dp3_3c444_ch84-85.h5"
RUN = B / "run"
FIGDIR = REPO / "figures" / "quiet2015" / "rapthor_walkthrough"
SUN_RA, SUN_DEC = 248.80454, -22.00776        # Sun at mid-scan (degrees)
CAL_RA, CAL_DEC = 332.3931, -14.6787          # 3C444 scan pointing
RSUN = 975.0                                  # optical solar radius on 3 Dec 2015 (arcsec)
C = 299792458.0
NO_SIGNAL = "Tile015"


def save(fig, out):
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(out, bbox_inches="tight", dpi=150)
    return fig


# --------------------------------------------------------------------------- reading
def tab(path, sub=""):
    from casacore.tables import table
    return table(str(path) + (f"/{sub}" if sub else ""), ack=False)


def _radec(d):
    return np.array([d[0] % 360, d[1]])   # RA in 0-360 deg, Dec as is


def ms_info(ms):
    """Times, channel frequencies (MHz), antenna names and positions of a measurement set."""
    t = tab(ms)
    times = np.unique(t.getcol("TIME"))
    f = tab(ms, "SPECTRAL_WINDOW").getcol("CHAN_FREQ")[0] / 1e6
    a = tab(ms, "ANTENNA")
    return {"rows": t.nrows(), "times": times, "dt": float(np.median(np.diff(times))) if len(times) > 1 else 0.0,
            "freq": f, "names": list(a.getcol("NAME")), "pos": a.getcol("POSITION"),
            "phase_dir": _radec(np.degrees(tab(ms, "FIELD").getcol("PHASE_DIR")[0, 0])),
            "cols": t.colnames()}


def one_step(ms, k=None, col="DATA"):
    """All baselines of one time step k (default: the middle one): data, flags, uvw, tile numbers."""
    t = tab(ms)
    times = np.unique(t.getcol("TIME", 0, -1, 1000))
    nb = int(np.sum(t.getcol("TIME", 0, 20000) == t.getcol("TIME", 0, 1)[0]))
    n = t.nrows() // nb
    k = n // 2 if k is None else k
    r = k * nb
    return {"data": t.getcol(col, r, nb), "flag": t.getcol("FLAG", r, nb), "uvw": t.getcol("UVW", r, nb),
            "a1": t.getcol("ANTENNA1", r, nb), "a2": t.getcol("ANTENNA2", r, nb),
            "time": t.getcol("TIME", r, 1)[0], "nsteps": n}


def read_skymodel(path):
    """makesourcedb text sky model -> dict of arrays (name, type, patch, ra, dec [deg], I [Jy])."""
    lines = open(path).read().splitlines()
    head = next(l for l in lines if l.lower().lstrip("# ").startswith("format"))
    cols = [c.split("=")[0].strip().lower() for c in re.split(r",(?![^\[]*\])", head.split("=", 1)[1])]
    out = {k: [] for k in ("name", "type", "patch", "ra", "dec", "i", "maj")}
    from astropy.coordinates import Angle
    import astropy.units as u
    for l in lines:
        if not l.strip() or l.lstrip().startswith("#") or l is head or l.lower().startswith("format"):
            continue
        v = [x.strip() for x in re.split(r",(?![^\[]*\])", l)]   # commas inside [..] belong to one field
        if len(v) < 5 or not v[cols.index("name")]:
            continue                       # patch definition lines start with an empty name
        get = lambda k: v[cols.index(k)] if k in cols and cols.index(k) < len(v) else ""
        ra = Angle(get("ra"), unit=u.hourangle).deg % 360   # WSClean writes e.g. -07:54 for 16:05
        d = get("dec").split(".")
        dec = Angle(f"{d[0]}d{d[1]}m{d[2]}.{d[3] if len(d) > 3 else 0}s").deg
        out["name"].append(get("name")); out["type"].append(get("type")); out["patch"].append(get("patch"))
        out["ra"].append(ra); out["dec"].append(dec); out["i"].append(float(get("i") or 0))
        out["maj"].append(float(get("majoraxis") or 0))
    return {k: np.array(v) for k, v in out.items()}


def sep_deg(ra, dec, ra0, dec0):
    r, d, r0, d0 = map(np.radians, (ra, dec, ra0, dec0))
    return np.degrees(np.arccos(np.clip(np.sin(d) * np.sin(d0) + np.cos(d) * np.cos(d0) * np.cos(r - r0), -1, 1)))


def read_h5(path, soltab="amplitude000", solset="sol000"):
    """h5parm solution table -> values, flags and axes."""
    import h5py
    with h5py.File(path, "r") as h:
        s = h[solset][soltab]
        val = s["val"][...]
        w = s["weight"][...] if "weight" in s else np.ones_like(val)
        axes = s["val"].attrs["AXES"].decode().split(",")
        ax = {a: s[a][...] for a in axes}
    ax["ant"] = np.array([x.decode() if isinstance(x, bytes) else x for x in ax["ant"]])
    return val, w, axes, ax


def fits_image(path):
    with fits.open(path) as h:
        hdu = next(x for x in h if x.data is not None)
        return np.squeeze(np.asarray(hdu.data, float)), hdu.header.copy()


def run_log_command(op, step):
    """The command rapthor ran for one step of one operation, read from the run's logs."""
    d = RUN / "logs" / op
    for f in sorted(d.glob(f"*{step}*000.log")) + sorted(d.glob("*.log")):
        txt = f.read_text(errors="replace")
        m = re.search(r"\$ (\S+) \\\n((?:\s+.*\\\n)+\s+.*\n)", txt)
        if m and step in f.name:
            args = [a.strip().rstrip("\\").strip() for a in m.group(2).splitlines()]
            return m.group(1), [a for a in args if a]
    return None, []


# --------------------------------------------------------------------------- Part A diagrams
def _box(ax, x, y, w, h, text, fc, fs=9):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.02",
                                fc=fc, ec="0.3", lw=1))
    ax.text(x, y, text, ha="center", va="center", fontsize=fs, wrap=True)


def _arrow(ax, p, q, **kw):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=14, lw=1.3, color="0.25", **kw))


def fig_A1_chain(out=None):
    """From raw data to the final map: our steps before rapthor, then rapthor's rounds."""
    fig, ax = plt.subplots(figsize=(11, 3.2))
    ax.set_xlim(0, 11); ax.set_ylim(0, 3.2); ax.axis("off")
    steps = [(0.8, "raw data\nSun and 3C444\n(converted by\nthe archive)", "#eeeeee"),
             (2.6, "gains from\n3C444\n(DP3, B2-B3)", "#cfe2f3"),
             (4.4, "apply to Sun,\nshift to Sun,\naverage (B4)", "#cfe2f3"),
             (6.2, "attenuation\ncorrection\n(B5)", "#cfe2f3"),
             (8.0, "rapthor:\nstarting model,\n3 rounds\n(B6-B12)", "#f9cb9c"),
             (9.9, "map in\nbrightness\ntemperature\n(B13)", "#d9ead3")]
    for x, t, c in steps:
        _box(ax, x, 1.6, 1.5, 1.7, t, c)
    for (x1, _, _), (x2, _, _) in zip(steps[:-1], steps[1:]):
        _arrow(ax, (x1 + 0.78, 1.6), (x2 - 0.78, 1.6))
    ax.text(3.5, 2.85, "our steps, before rapthor (on LOFAR another pipeline, LINC, does this)",
            ha="center", fontsize=9, color="#1f4e79")
    ax.plot([1.85, 7.0], [2.6, 2.6], color="#1f4e79", lw=1)
    ax.text(8.0, 2.85, "rapthor", ha="center", fontsize=9, color="#b45f06")
    return save(fig, out)


def fig_A2_round(out=None):
    """One self-calibration round of rapthor."""
    fig, ax = plt.subplots(figsize=(9, 4.4))
    ax.set_xlim(0, 9); ax.set_ylim(0, 4.4); ax.axis("off")
    pos = {"model": (1.5, 3.3), "group": (4.5, 3.3), "cal": (7.5, 3.3),
           "pred": (7.5, 1.1), "img": (4.5, 1.1), "find": (1.5, 1.1)}
    txt = {"model": "sky model\n(list of sources)",
           "group": "group sources into\ncalibration patches\n(here: 1 patch)",
           "cal": "calibrate:\nfit one phase per tile\nevery 10 s (DP3)",
           "pred": "subtract sources\noutside the image\n(DP3, round 1 only)",
           "img": "image the Sun\nwith the new phases\n(WSClean)",
           "find": "find sources in the\nimage: new sky model\n(PyBDSF)"}
    for k, (x, y) in pos.items():
        _box(ax, x, y, 2.3, 1.2, txt[k], "#f9cb9c" if k in ("cal", "img") else "#fde9d9")
    for a, b in (("model", "group"), ("group", "cal"), ("cal", "pred"), ("pred", "img"), ("img", "find")):
        (x1, y1), (x2, y2) = pos[a], pos[b]
        if y1 == y2:
            s = 1 if x2 > x1 else -1
            _arrow(ax, (x1 + s * 1.2, y1), (x2 - s * 1.2, y2))
        else:
            _arrow(ax, (x1, y1 - 0.65), (x2, y2 + 0.65))
    _arrow(ax, (1.5, 1.75), (1.5, 2.65))
    ax.text(0.55, 2.2, "next\nround", fontsize=9, ha="center", color="#b45f06")
    return save(fig, out)


def fig_A3_directions(out=None):
    """One direction versus several: what rapthor did with one patch (raw_A5) and with up to 8 (raw_B)."""
    fig, axs = plt.subplots(1, 2, figsize=(11, 4.8))
    rb = read_skymodel(B / "extra/rawB/calibration_skymodel.txt")
    ra5 = read_skymodel(RUN / "skymodels/calibrate_1/calibration_skymodel.txt")
    for ax, s, title in ((axs[0], ra5, "raw_A5: one calibration patch for the whole field"),
                         (axs[1], rb, "raw_B: rapthor's own grouping into 8 patches")):
        pat = np.unique(s["patch"])
        cmap = plt.get_cmap("tab10")
        for j, p in enumerate(pat):
            m = s["patch"] == p
            ax.scatter(s["ra"][m], s["dec"][m], s=4 + 40 * np.sqrt(np.clip(s["i"][m], 0, None) / s["i"].max()),
                       color=cmap(j % 10), label=f"{p} ({m.sum()})", alpha=0.8, rasterized=True)
        ax.add_patch(Rectangle((SUN_RA - 1, SUN_DEC - 1), 2, 2, fill=False, lw=1.2, color="k"))
        ax.set_xlim(SUN_RA + 9, SUN_RA - 9); ax.set_ylim(SUN_DEC - 8, SUN_DEC + 8)
        ax.set_xlabel("right ascension (deg)"); ax.set_ylabel("declination (deg)")
        ax.set_title(title, fontsize=10)
        ax.legend(fontsize=7, loc="lower left", title="patch (sources)", title_fontsize=7)
        ax.text(SUN_RA - 1.1, SUN_DEC + 1.2, "image (2°)", fontsize=8)
    return save(fig, out)


# --------------------------------------------------------------------------- B1 raw data
def tile_median_amp(ms, nsteps=6):
    """Median cross-correlation amplitude per tile over a few time steps (XX, all channels)."""
    info = ms_info(ms)
    n = len(info["names"])
    vals = [[] for _ in range(n)]
    s0 = one_step(ms)
    for k in np.linspace(0.2, 0.8, nsteps) * s0["nsteps"]:
        s = one_step(ms, int(k))
        x = s["a1"] != s["a2"]
        amp = np.median(np.abs(s["data"][x][..., 0]), axis=1)
        for a, b, v in zip(s["a1"][x], s["a2"][x], amp):
            vals[a].append(v); vals[b].append(v)
    return np.array([np.median(v) for v in vals]), info["names"]


def fig_B1_raw(out=None):
    """Raw amplitude against baseline length for the Sun and 3C444, and the tile without signal."""
    fig, axs = plt.subplots(1, 3, figsize=(14, 4.2), gridspec_kw={"width_ratios": [1, 1, 1.25]})
    for ax, ms, name, col in ((axs[0], SUN_RAW, "Sun scan, 03:42 UT", "tab:orange"),
                              (axs[1], CAL_RAW, "3C444 scan, 07:05 UT", "tab:blue")):
        s = one_step(ms)
        f = ms_info(ms)["freq"]
        lam = C / (np.mean(f) * 1e6)
        x = s["a1"] != s["a2"]
        uv = np.hypot(s["uvw"][x, 0], s["uvw"][x, 1]) / lam
        amp = np.median(np.abs(s["data"][x][..., 0]), axis=1)
        nosig = np.isin(s["a1"][x], [4]) | np.isin(s["a2"][x], [4])
        ax.scatter(uv[~nosig], amp[~nosig], s=2, color=col, alpha=0.4, rasterized=True, label="all other pairs")
        ax.scatter(uv[nosig], np.full(nosig.sum(), 3.0), s=6, color="k", label=f"pairs with {NO_SIGNAL}: exactly 0")
        ax.axhline(3.0, color="k", lw=0.5, ls=":")
        ax.set_xscale("log"); ax.set_yscale("log"); ax.set_ylim(2, None)
        ax.text(uv.max(), 3.6, "0 (drawn here)", ha="right", fontsize=8)
        ax.set_xlabel("baseline length (wavelengths)"); ax.set_ylabel("raw amplitude (correlator units)")
        ax.set_title(name, fontsize=10); ax.legend(fontsize=8, markerscale=3)
    med, names = tile_median_amp(CAL_RAW, 4)
    ax = axs[2]
    ax.bar(np.arange(len(med)), med, color=["k" if n == NO_SIGNAL else "tab:blue" for n in names], width=1.0)
    ax.set_xlabel("tile (in the order of the data file)"); ax.set_ylabel("median raw amplitude")
    ax.set_title(f"3C444: median amplitude of each tile ({NO_SIGNAL} in black)", fontsize=10)
    k = names.index(NO_SIGNAL)
    ax.annotate(f"{NO_SIGNAL}: {med[k]:.0f}", (k, 2), (k + 15, 30), arrowprops=dict(arrowstyle="->"), fontsize=9,
                bbox=dict(fc="w", ec="none"))
    fig.tight_layout()
    return save(fig, out)


# --------------------------------------------------------------------------- B2 sky model of 3C444
def fig_B2_skymodel(out=None):
    s = read_skymodel(SKY_3C444)
    f = 108e6
    fig, axs = plt.subplots(1, 2, figsize=(12, 4.8), gridspec_kw={"width_ratios": [1.3, 1]})
    ax = axs[0]
    big = s["type"] == "GAUSSIAN"
    sc = ax.scatter(s["ra"], s["dec"], s=5 + 120 * s["i"] / s["i"].max(), c=np.log10(s["i"]), cmap="viridis",
                    edgecolor=np.where(big, "r", "none"), rasterized=True)
    ax.add_patch(Circle((CAL_RA, CAL_DEC), 20, fill=False, ls="--", color="0.4"))
    k = np.argmax(s["i"])
    ax.annotate(f"3C444, the brightest ({s['i'][k]:.0f} Jy)", (s["ra"][k], s["dec"][k]),
                (s["ra"][k] + 8, s["dec"][k] + 9), arrowprops=dict(arrowstyle="->"), fontsize=8)
    ax.set_aspect(1 / np.cos(np.radians(CAL_DEC)))
    ax.set_xlim(CAL_RA + 24, CAL_RA - 24); ax.set_ylim(CAL_DEC - 22, CAL_DEC + 22)
    ax.set_xlabel("right ascension (deg)"); ax.set_ylabel("declination (deg)")
    ax.set_title("The 300 brightest catalogue sources within 20° of the pointing\n"
                 "(colour: log10 flux at 200 MHz; red edge: extended source)", fontsize=10)
    plt.colorbar(sc, ax=ax, label="log10 flux density at 200 MHz (Jy)")
    ax = axs[1]
    ax.hist(s["i"], bins=np.logspace(np.log10(s["i"].min()), np.log10(s["i"].max()), 30), color="tab:blue")
    ax.set_xscale("log"); ax.set_xlabel("flux density at 200 MHz (Jy)"); ax.set_ylabel("number of sources")
    ax.set_title(f"{len(s['i'])} sources, {s['i'].sum():.0f} Jy in total at 200 MHz", fontsize=10)
    fig.tight_layout()
    return save(fig, out)


# --------------------------------------------------------------------------- B3 DP3 gains on 3C444
def fig_B3_gains(out=None, tiles=("Tile011", "Tile032", "Tile058", "Tile083", "Tile121", "Tile151")):
    amp, _, axes, ax_ = read_h5(SOL_3C444, "amplitude000")
    ph, _, _, _ = read_h5(SOL_3C444, "phase000")
    f = ax_["freq"] / 1e6
    def per_tile(v):   # -> (freq, ant, pol)
        v = np.moveaxis(v, [axes.index("freq"), axes.index("ant")], [0, 1])
        return v.reshape(v.shape[0], v.shape[1], -1)
    A, P = per_tile(amp), per_tile(ph)
    names = list(ax_["ant"])
    fig, axs = plt.subplots(2, 2, figsize=(13, 7), sharex=True)
    for pol, lab in ((0, "X feed"), (1, "Y feed")):
        for t in tiles:
            k = names.index(t)
            axs[0, pol].plot(f, A[:, k, pol], ".-", ms=3, lw=0.8, label=t)
            axs[1, pol].plot(f, np.degrees(np.angle(np.exp(1j * (P[:, k, pol] - P[:, names.index("Tile011"), pol])))),
                             ".-", ms=3, lw=0.8)
        axs[0, pol].plot(f, np.nanmedian(A[:, :, pol], 1), "k-", lw=2, label="median of all tiles")
        k = names.index(NO_SIGNAL)
        axs[0, pol].plot(f, A[:, k, pol], "x", color="r", ms=5, label=f"{NO_SIGNAL} (no signal, flagged)")
        axs[0, pol].set_title(f"amplitude, {lab}", fontsize=10)
        axs[1, pol].set_title(f"phase relative to Tile011, {lab}", fontsize=10)
        axs[1, pol].set_xlabel("frequency (MHz)")
        axs[0, pol].set_ylim(0, 2)
    axs[0, 0].set_ylabel("gain amplitude"); axs[1, 0].set_ylabel("phase (deg)")
    axs[0, 0].legend(fontsize=7, ncol=3)
    for a in axs.flat:
        a.axvline(108.16, color="0.6", lw=0.8)   # boundary between coarse channels 84 and 85
    fig.tight_layout()
    return save(fig, out)


# --------------------------------------------------------------------------- B4 apply, shift, average
def fig_B4_apply(out=None):
    """The Sun before and after: raw (correlator units, phase centre = pointing) and calibrated
    (Jy, phase centre = Sun, 160 kHz)."""
    fig, axs = plt.subplots(1, 3, figsize=(14, 4.2))
    for ms, lab, col, ax in ((SUN_RAW, "raw", "0.5", axs[0]), (SUN_CAL, "calibrated", "tab:orange", axs[1])):
        s = one_step(ms)
        lam = C / (np.mean(ms_info(ms)["freq"]) * 1e6)
        x = (s["a1"] != s["a2"]) & ~s["flag"][..., 0].all(1)
        uv = np.hypot(s["uvw"][x, 0], s["uvw"][x, 1]) / lam
        d = np.where(s["flag"][x][..., 0], np.nan, s["data"][x][..., 0])
        amp = np.nanmedian(np.abs(d), 1)
        ax.scatter(uv, amp, s=2, color=col, alpha=0.5, rasterized=True)
        ax.set_xscale("log"); ax.set_yscale("log")
        ax.set_xlabel("baseline length (wavelengths)")
        ax.set_ylabel("amplitude (correlator units)" if lab == "raw" else "amplitude (Jy)")
        ax.set_title(f"Sun, {lab}: amplitude against baseline length", fontsize=10)
        if lab == "calibrated":
            ph = np.nanmean(np.angle(d), 1)
    # phase: raw vs shifted, short baselines only
    ax = axs[2]
    for ms, lab, col in ((SUN_RAW, "raw (phase centre = pointing)", "0.5"),
                         (SUN_CAL, "calibrated, phase centre = Sun", "tab:orange")):
        s = one_step(ms)
        lam = C / (np.mean(ms_info(ms)["freq"]) * 1e6)
        x = (s["a1"] != s["a2"]) & ~s["flag"][..., 0].all(1)
        uv = np.hypot(s["uvw"][x, 0], s["uvw"][x, 1]) / lam
        d = np.where(s["flag"][x][..., 0], np.nan, s["data"][x][..., 0])
        m = uv < 60
        ax.hist(np.degrees(np.angle(np.nanmean(d[m], 1))), bins=36, range=(-180, 180), histtype="step",
                lw=1.5, color=col, label=lab)
    ax.set_xlabel("visibility phase (deg), baselines shorter than 60 wavelengths")
    ax.set_ylabel("number of baselines"); ax.legend(fontsize=8)
    ax.set_title("Short baselines see the whole Sun: after calibration\nand the shift their phases gather near 0°",
                 fontsize=10)
    fig.tight_layout()
    return save(fig, out)


# --------------------------------------------------------------------------- B5 attenuation
def atten(meta):
    return float(fits.getheader(meta)["ATTEN_DB"])


def fig_B5_attenuation(out=None):
    import sys
    sys.path.insert(0, str(REPO / "scripts" / "pipelines"))
    import rapthor as rp
    sun_db, cal_db = atten(SUN_META), atten(CAL_META)
    k = 10 ** ((sun_db - cal_db) / 10)
    fig, axs = plt.subplots(1, 3, figsize=(15, 4.6), gridspec_kw={"width_ratios": [0.8, 1, 1], "wspace": 0.35})
    ax = axs[0]
    ax.bar(["3C444 scan", "Sun scan"], [cal_db, sun_db], color=["tab:blue", "tab:orange"])
    ax.set_ylabel("receiver attenuation (dB)")
    ax.set_title(f"{sun_db - cal_db:.0f} dB more on the Sun:\nthe Sun data are {k:.2f}× too faint", fontsize=10)
    recs = []
    for path, lab in ((B / "extra/noatt/image_3/field-MFS-image-pb.fits.fz", "without the correction"),
                      (RUN / "images/image_3/field-MFS-image-pb.fits.fz", f"with the correction (×{k:.2f})")):
        img, h = fits_image(path)
        hpc, ext = rp.radec_to_hpc(img, h, fov_arcsec=rp.FOV + 100.0, cell_arcsec=40.0)
        bm = (h["BMAJ"] * 3600, h["BMIN"] * 3600)
        tb = rp.rj_mk(hpc, h["CRVAL3"], *bm)
        recs.append((tb, ext, lab, rp.disc_flux_jy(tb, ext, h["CRVAL3"])))
    vmax = max(np.nanmax(r[0]) for r in recs)
    for ax, (tb, ext, lab, fl) in zip(axs[1:], recs):
        im = ax.imshow(tb, origin="lower", extent=ext, cmap="jet", vmin=0, vmax=vmax)
        ax.add_patch(Circle((0, 0), RSUN, fill=False, color="w", lw=1))
        ax.set_xlim(-2200, 2200); ax.set_ylim(-2200, 2200)
        ax.set_title(f"rapthor round 3, {lab}\npeak {np.nanmax(tb):.2f} MK, {fl / 1e3:.1f} kJy within 2 R☉",
                     fontsize=10)
        ax.set_xlabel("solar X (arcsec)")
    axs[1].set_ylabel("solar Y (arcsec)")
    plt.colorbar(im, ax=axs[1:], label="brightness temperature (MK), one scale")
    return save(fig, out)


# --------------------------------------------------------------------------- B6 starting model
def _offsets(ra, dec, ra0=SUN_RA, dec0=SUN_DEC):
    """Offsets from the Sun in degrees (east to the left)."""
    return ((ra - ra0 + 180) % 360 - 180) * np.cos(np.radians(dec0)), dec - dec0


def fig_B6_start_model(out=None):
    img, h = fits_image(RUN / "skymodel/init-image.fits")
    n = img.shape[0]; d = abs(h["CDELT1"])
    ext = [n / 2 * d, -n / 2 * d, -n / 2 * d, n / 2 * d]
    allc = read_skymodel(RUN / "skymodel/init-sources.txt")
    kept = read_skymodel(RUN / "skymodel/init-filt-sources.txt")
    fig, axs = plt.subplots(1, 2, figsize=(13, 5.6))
    ax = axs[0]
    v = np.nanpercentile(img, 99.9)
    im = ax.imshow(img, origin="lower", extent=ext, cmap="gray_r", vmin=-0.02 * v, vmax=0.1 * v)
    keep = set(zip(np.round(kept["ra"], 5), np.round(kept["dec"], 5)))
    k = np.array([(a, b) in keep for a, b in zip(np.round(allc["ra"], 5), np.round(allc["dec"], 5))])
    x, y = _offsets(allc["ra"], allc["dec"])
    ax.scatter(x[k], y[k], s=14, facecolor="none", edgecolor="tab:green", lw=1, label=f"kept ({k.sum()})", rasterized=True)
    ax.scatter(x[~k], y[~k], s=16, color="tab:red", marker="x", lw=1, label=f"dropped ({(~k).sum()})", rasterized=True)
    ax.set_xlim(ext[0], ext[1]); ax.set_ylim(ext[2], ext[3])
    ax.set_xlabel("offset from the Sun, east–west (deg)"); ax.set_ylabel("offset from the Sun, north–south (deg)")
    ax.set_title("WSClean image of the whole 16° field (as observed)\nwith its clean components", fontsize=10)
    ax.legend(fontsize=8, loc="lower left")
    ax = axs[1]
    r = sep_deg(allc["ra"], allc["dec"], SUN_RA, SUN_DEC)
    bins = np.linspace(0, 12, 25)
    ax.hist(r[k], bins=bins, weights=allc["i"][k], color="tab:green", alpha=0.7, label="kept")
    ax.hist(r[~k], bins=bins, weights=np.abs(allc["i"][~k]), color="tab:red", alpha=0.6, label="dropped (|flux|)")
    ax.set_yscale("log"); ax.set_xlabel("distance from the Sun (deg)"); ax.set_ylabel("flux of the components (Jy)")
    ax.set_title(f"Kept: {kept['i'].sum():.0f} Jy in total, {kept['i'][sep_deg(kept['ra'], kept['dec'], SUN_RA, SUN_DEC) < 1].sum():.0f} Jy within 1° of the Sun",
                 fontsize=10)
    ax.legend(fontsize=8)
    fig.tight_layout()
    return save(fig, out)


# --------------------------------------------------------------------------- B7 patches
def fig_B7_patches(out=None):
    s = read_skymodel(RUN / "skymodels/calibrate_1/calibration_skymodel.txt")
    src = read_skymodel(RUN / "skymodels/calibrate_1/source_skymodel.txt")
    fig, axs = plt.subplots(1, 2, figsize=(12, 5))
    for ax, m, title, lim in ((axs[0], s, "the whole field: every source in one patch", 9),
                              (axs[1], src, "around the Sun: the same sources, grouped by\nrapthor into nearby clumps (one colour each)", 1.2)):
        x, y = _offsets(m["ra"], m["dec"])
        pats, idx = np.unique(m["patch"], return_inverse=True)
        ax.scatter(x, y, s=4 + 60 * np.sqrt(np.clip(m["i"], 0, None) / m["i"].max()), c=idx, cmap="tab20",
                   rasterized=True)
        ax.add_patch(Rectangle((-1, -1), 2, 2, fill=False, color="k", lw=1.2))
        ax.add_patch(Circle((0, 0), RSUN / 3600, fill=False, color="tab:orange", lw=1.2))
        ax.set_xlim(lim, -lim); ax.set_ylim(-lim, lim); ax.set_aspect("equal")
        ax.set_xlabel("offset from the Sun, east–west (deg)"); ax.set_ylabel("north–south (deg)")
        what = "calibration patch" if m is s else "group"
        ax.set_title(f"{title}\n{len(m['i'])} sources, {len(pats)} {what}{'s' if len(pats) > 1 else ''}", fontsize=10)
    axs[0].text(-1.1, 1.15, "image (2°)", fontsize=8)
    fig.tight_layout()
    return save(fig, out)


# --------------------------------------------------------------------------- B8 phase solutions
def _phase_tiles(r):
    ph, w, axes, ax_ = read_h5(RUN / f"solutions/calibrate_{r}/field-solutions-fast-phase.h5", "phase000")
    v = np.moveaxis(ph, [axes.index("time"), axes.index("ant")], [0, 1]).reshape(ph.shape[axes.index("time")],
                                                                                 ph.shape[axes.index("ant")], -1)
    return v[..., 0], ax_["time"], list(ax_["ant"])


def fig_B8_phases(out=None, tiles=("Tile032", "Tile058", "Tile083", "Tile121", "Tile151", "Tile166")):
    info = ms_info(SUN_CAL)
    pos = info["pos"]; names = info["names"]
    core = np.median(pos, 0)
    dist = np.linalg.norm(pos - core, axis=1)
    fig, axs = plt.subplots(2, 3, figsize=(15, 7.5))
    for j, r in enumerate((1, 2, 3)):
        v, t, ant = _phase_tiles(r)
        ref = ant.index("Tile011")
        dv = np.degrees(np.angle(np.exp(1j * (v - v[:, [ref]]))))
        tm = (t - t[0]) / 60
        for name in tiles:
            k = ant.index(name)
            axs[0, j].plot(tm, dv[:, k], ".-", ms=3, lw=0.8,
                           label=f"{name} ({dist[names.index(name)]:.0f} m from the centre)")
        axs[0, j].set_ylim(-180, 180); axs[0, j].set_xlabel("minutes since 03:39:36 UT")
        axs[0, j].set_title(f"round {r}: phase correction every 10 s\n(relative to Tile011)", fontsize=10)
        sd = np.degrees(np.std(np.unwrap(v - v[:, [ref]], axis=0), axis=0))
        d = np.array([dist[names.index(a)] for a in ant])
        axs[1, j].scatter(d, sd, s=8, rasterized=True)
        axs[1, j].set_xscale("log"); axs[1, j].set_xlabel("distance of the tile from the array centre (m)")
        axs[1, j].set_ylim(0, 10)
        axs[1, j].set_title(f"round {r}: how much each tile's phase moves\nduring the 5 min (standard deviation)",
                            fontsize=10)
    axs[0, 0].set_ylabel("phase (deg)"); axs[1, 0].set_ylabel("standard deviation (deg)")
    axs[0, 0].legend(fontsize=7)
    fig.tight_layout()
    return save(fig, out)


# --------------------------------------------------------------------------- B9 outliers
def fig_B9_outliers(out=None):
    o = read_skymodel(RUN / "skymodels/predict_1/outlier_1_predict_skymodel.txt")
    sct = read_skymodel(RUN / "skymodels/predict_1/sector_1_predict_skymodel.txt")
    fig, ax = plt.subplots(figsize=(7.5, 6.5))
    tot = o["i"].sum() + sct["i"].sum()
    for m, col, lab in ((o, "tab:red", "outside the image: subtracted"), (sct, "tab:green", "inside the image: kept")):
        x, y = _offsets(m["ra"], m["dec"])
        ax.scatter(x, y, s=4 + 60 * np.sqrt(np.clip(m["i"], 0, None) / max(o["i"].max(), sct["i"].max())),
                   color=col, label=f"{lab}: {len(m['i'])} sources, {100 * m['i'].sum() / tot:.0f} % of the model flux",
                   rasterized=True)
    ax.add_patch(Rectangle((-1, -1), 2, 2, fill=False, color="k", lw=1.2))
    ax.set_xlim(9, -9); ax.set_ylim(-9, 9); ax.set_aspect("equal")
    ax.set_xlabel("offset from the Sun, east–west (deg)"); ax.set_ylabel("north–south (deg)")
    ax.set_title("Round 1: sources outside the 2° image are predicted\nwith the new phases and subtracted from the data",
                 fontsize=10)
    ax.legend(fontsize=8, loc="lower left")
    return save(fig, out)


# --------------------------------------------------------------------------- B10-B12 images
def sector_image(r, kind="image"):
    """Round r image (kind: dirty, image, image-pb, model-pb, residual) in Jy/beam, with offsets in arcmin."""
    img, h = fits_image(RUN / f"images/image_{r}/field-MFS-{kind}.fits.fz")
    n0, n1 = img.shape
    d = abs(h["CDELT1"]) * 60
    cx, cy = h["CRPIX1"] - 1, h["CRPIX2"] - 1
    ext = [cx * d, -(n1 - cx) * d, -cy * d, (n0 - cy) * d]
    return img, ext, h


def _sun(ax):
    ax.add_patch(Circle((0, 0), RSUN / 60, fill=False, color="k", lw=0.8, ls="--"))


def fig_B10_image(out=None, r=1):
    fig, axs = plt.subplots(1, 4, figsize=(16, 4.3))
    for ax, kind, title in zip(axs, ("dirty", "image", "model-pb", "residual"),
                               ("dirty image (before cleaning)", "cleaned image", "clean model",
                                "residual (image minus model)")):
        img, ext, h = sector_image(r, kind)
        v = np.nanmax(sector_image(r, "image")[0])
        lim = (-0.1 * v, 0.1 * v) if kind == "residual" else (-0.05 * v, v)
        if kind == "model-pb":
            lim = (0, np.nanpercentile(img[img > 0], 99) if np.any(img > 0) else 1)
        im = ax.imshow(img, origin="lower", extent=ext, cmap="RdBu_r" if kind == "residual" else "inferno",
                       vmin=lim[0], vmax=lim[1], interpolation="nearest")
        _sun(ax)
        ax.set_xlim(40, -40); ax.set_ylim(-40, 40)
        ax.set_title(f"round {r}: {title}", fontsize=10)
        ax.set_xlabel("offset east–west (arcmin)")
        plt.colorbar(im, ax=ax, shrink=0.8, label="Jy/beam" if kind != "model-pb" else "Jy/pixel")
    axs[0].set_ylabel("offset north–south (arcmin)")
    fig.tight_layout()
    return save(fig, out)


def fig_B11_pybdsf(out=None, r=1):
    img, ext, h = sector_image(r, "image-pb")
    s = read_skymodel(RUN / f"skymodels/image_{r}/sector_1.true_sky.txt")
    x, y = _offsets(s["ra"], s["dec"])
    fig, axs = plt.subplots(1, 2, figsize=(12, 5.2))
    ax = axs[0]
    ax.imshow(img, origin="lower", extent=ext, cmap="gray_r", vmin=0, vmax=np.nanmax(img))
    ax.scatter(x * 60, y * 60, s=6, c=np.clip(s["i"], 0, None), cmap="autumn", rasterized=True)
    _sun(ax); ax.set_xlim(40, -40); ax.set_ylim(-40, 40)
    ax.set_xlabel("offset east–west (arcmin)"); ax.set_ylabel("offset north–south (arcmin)")
    ax.set_title(f"round {r}: the {len(s['i'])} components of the new sky model\nover the image", fontsize=10)
    ax = axs[1]
    ax.hist(s["i"], bins=40, color="tab:orange")
    ax.set_xlabel("flux of one component (Jy)"); ax.set_ylabel("number")
    ax.set_title(f"sum of the components: {s['i'].sum() / 1e3:.1f} kJy", fontsize=10)
    fig.tight_layout()
    return save(fig, out)


def fig_B12_rounds(out=None):
    fig, axs = plt.subplots(2, 3, figsize=(14, 8.5))
    imgs = [sector_image(r, "image") for r in (1, 2, 3)]
    v = max(np.nanmax(i[0]) for i in imgs)
    for j, (img, ext, h) in enumerate(imgs):
        ax = axs[0, j]
        im = ax.imshow(img, origin="lower", extent=ext, cmap="inferno", vmin=0, vmax=v)
        ax.contour(img, levels=[0.8 * np.nanmax(img)], extent=ext, colors="cyan", linewidths=1)
        _sun(ax); ax.set_xlim(45, -45); ax.set_ylim(-45, 45)
        res = sector_image(j + 1, "residual")[0]
        ax.set_title(f"round {j + 1}: peak {np.nanmax(img):.0f} Jy/beam,\nresidual rms {np.nanstd(res):.1f} Jy/beam",
                     fontsize=10)
    plt.colorbar(im, ax=axs[0, :], shrink=0.8, label="Jy/beam")
    for j, (a, b) in enumerate(((1, 2), (2, 3), (1, 3))):
        ax = axs[1, j]
        d = imgs[b - 1][0] - imgs[a - 1][0]
        im2 = ax.imshow(d, origin="lower", extent=imgs[0][1], cmap="RdBu_r", vmin=-0.1 * v, vmax=0.1 * v)
        _sun(ax); ax.set_xlim(45, -45); ax.set_ylim(-45, 45)
        ax.set_title(f"round {b} minus round {a}", fontsize=10)
        ax.set_xlabel("offset east–west (arcmin)")
    plt.colorbar(im2, ax=axs[1, :], shrink=0.8, label="Jy/beam")
    axs[0, 0].set_ylabel("north–south (arcmin)"); axs[1, 0].set_ylabel("north–south (arcmin)")
    return save(fig, out)


def fig_B13_compare(out=None):
    import sys
    sys.path.insert(0, str(REPO / "scripts" / "pipelines"))
    import rapthor as rp
    return rp.plot("1133149192_ch84_raw_A5", Path(out) if out else FIGDIR / "B13_compare.svg")
