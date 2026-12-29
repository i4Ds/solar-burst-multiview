"""Deep dive 27 August 2014 (1093148224): figures of the pipeline results, from the products kept on calculon.

    python aug27_results.py OUTDIR

Reads the map cubes (overnight/analysis/qs2_1093148224_ch*_qs.npz, Stokes I, 28 x 10 s, kK), the QA results
(qs/1093148224/qa*/), the state markers and the two metafits. Writes one SVG (real text, maps rasterized) and
one PNG per figure into OUTDIR. Colour table: jet, 0-1.6 MK (the quiet-Sun standard), compact sources saturate.
"""
import glob, json, sys
from collections import Counter
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Ellipse, Patch

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
S = Path("/scratch/andre_csillaghy")
Q = S / "qs/1093148224"
OBS = "27 Aug 2014 04:16:55-04:21:35 UT (1093148224), Cen A calibration + self-calibration (P-AIRCARS)"
RSUN = 950.0                                 # arcsec, optical radius on 27 Aug 2014
VMAX = 1.6                                   # MK, the agreed scale
PAIRS = ["62-63", "69-70", "76-77", "84-85", "93-94", "103-104", "113-114", "125-126", "139-140", "153-154",
         "169-170", "187-188"]
FAILED = {p: v for p, v in {"62-63": (79.36, 80.64), "69-70": (88.32, 89.60), "76-77": (97.28, 98.56)}.items()
          if not Path(f"/scratch/andre_csillaghy/overnight/analysis/qs2_1093148224_ch{p}_qs.npz").exists()}
plt.rcParams.update({"font.size": 9, "svg.fonttype": "none"})
COL = {"pass": "#2ca02c", "warn": "#ff9f1c", "burst": "#1f77b4", "fail": "#d62728", "error": "#8e44ad", "skip": "#bbbbbb"}
LAB = {"pass": "pass", "warn": "warning", "burst": "burst frame (solar, kept)", "fail": "fail (instrumental)",
       "error": "error", "skip": "skipped"}


def status(e):
    """The result, with warnings that name a burst frame shown apart: they are solar."""
    return "burst" if e["status"] == "warn" and str(e.get("message", "")).startswith("burst frame") else e["status"]



def save(fig, name):
    fig.savefig(OUT / f"{name}.svg", dpi=110)
    fig.savefig(OUT / f"{name}.png", dpi=110)
    plt.close(fig)
    print("FIG", name, flush=True)


# ------------------------------------------------------------------ data
cubes = {}
for p in PAIRS:
    f = S / f"overnight/analysis/qs2_1093148224_ch{p}_qs.npz"
    if f.exists():
        z = np.load(f)
        cubes[p] = dict(f=z["freqs"], d=z["data"] / 1e3, t=z["times"], b=z["beams"], ext=z["extent"])
IMG = [p for p in PAIRS if p in cubes]
ext = cubes[IMG[0]]["ext"]
n = cubes[IMG[0]]["d"].shape[-1]
ax1 = np.linspace(ext[0], ext[1], n)
X, Y = np.meshgrid(ax1, ax1)
R = np.hypot(X, Y)
tsec = np.array([int(s[10:12]) * 60 + float(s[12:]) for s in cubes[IMG[0]]["t"]])
tsec -= tsec[0]


def disk_mask(m):
    """Pixels within 1.3 R_sun whose brightness is above half the median inside 0.5 R_sun (the disk)."""
    ref = np.nanmedian(m[R < 0.5 * RSUN])
    return (R < 1.3 * RSUN) & (m > 0.5 * ref)


def src_mask(m):
    """The compact west-limb source: within 250 arcsec of the brightest pixel of the 217 MHz mean map."""
    return np.hypot(X - XS, Y - YS) < 250


m217 = cubes["169-170"]["d"][:, 0].mean(0)
iy, ix = np.unravel_index(np.nanargmax(m217), m217.shape)
XS, YS = ax1[ix], ax1[iy]


def mapax(ax, m, title, beam=None, vmax=VMAX):
    im = ax.imshow(m, origin="lower", extent=ext, cmap="jet", vmin=0, vmax=vmax, interpolation="nearest",
                   rasterized=True)
    for r in (1, 2):
        ax.add_patch(Circle((0, 0), r * RSUN, fill=False, color="w", lw=0.6, ls="-" if r == 1 else "--"))
    if beam is not None:
        ax.add_patch(Ellipse((-1650, -1650), beam[1], beam[0], angle=beam[2], fill=False, color="w", lw=0.8))
    ax.set_xlim(-2000, 2000); ax.set_ylim(-2000, 2000)
    ax.set_title(title, fontsize=8); ax.tick_params(labelsize=6)
    return im


# ------------------------------------------------------------------ state per band
st = {f.name for f in (Q / "state").iterdir()}
fig, ax = plt.subplots(figsize=(12, 3.3), constrained_layout=True)
rows = [("pc_self", "self-calibration + imaging"), ("pc_check", "Cen A self-check"), ("pc_qa", "QA")]
for i, p in enumerate(PAIRS):
    for j, (k, _) in enumerate(rows):
        s = next((x for x in ("fail", "poor", "ok", "skip") if f"{k}@{p}.{x}" in st), "none")
        c = {"ok": COL["pass"], "poor": COL["warn"], "fail": COL["fail"], "skip": COL["skip"], "none": "w"}[s]
        ax.add_patch(plt.Rectangle((i, 2 - j), 0.95, 0.9, color=c))
        ax.text(i + 0.47, 2 - j + 0.45, s, ha="center", va="center", fontsize=8)
mhz = [FAILED[p][0] if p in FAILED else cubes[p]["f"][0] for p in PAIRS]
ax.set_xlim(0, 12); ax.set_ylim(0, 3)
ax.set_xticks([i + 0.47 for i in range(12)])
ax.set_xticklabels([f"{m:.0f} MHz\nch {p}" for m, p in zip(mhz, PAIRS)], fontsize=8)
ax.set_yticks([2.45, 1.45, 0.45]); ax.set_yticklabels([r[1] for r in rows])
ax.legend(handles=[Patch(color=COL["pass"], label="ok"), Patch(color=COL["warn"], label="poor"),
                   Patch(color=COL["fail"], label="fail"), Patch(color=COL["skip"], label="skip")],
          loc="upper left", bbox_to_anchor=(1, 1), fontsize=8)
ax.set_title("The 12 channel pairs and how far each got in the pipeline.\nThe 3 lowest crashed on 21 Dec in "
             "P-AIRCARS calc_uvtaper; imaged on 29 Dec after the patch (calculon P-AIRCARS 48a858694).")
save(fig, "bands_imaged")

# ------------------------------------------------------------------ the 24 channels, mean of the scan
fig, axs = plt.subplots(4, 6, figsize=(16, 11.2), constrained_layout=True)
k = 0
for p in PAIRS:
    for c in (0, 1):
        ax = axs.flat[k]; k += 1
        if p in FAILED:
            ax.set_facecolor("#eeeeee"); ax.set_xticks([]); ax.set_yticks([])
            ax.text(0.5, 0.5, f"{FAILED[p][c]:.2f} MHz\nno image:\nP-AIRCARS crash (calc_uvtaper)", ha="center",
                    va="center", transform=ax.transAxes, fontsize=9)
            continue
        m = cubes[p]["d"][:, c].mean(0)
        im = mapax(ax, m, f"{cubes[p]['f'][c]:.2f} MHz, peak {np.nanmax(m):.1f} MK", cubes[p]["b"][c])
fig.colorbar(im, ax=axs, shrink=0.5, label="Stokes I brightness temperature (MK), jet 0-1.6 MK, brighter saturates")
fig.suptitle(f"Final maps, mean of 28 x 10 s. {OBS}. White circles 1 and 2 R_sun, beam lower left. "
             "Axes arcsec.", fontsize=10)
save(fig, "maps_all_channels")

# ------------------------------------------------------------------ cuts
fig, axs = plt.subplots(1, 2, figsize=(14, 4.8), constrained_layout=True)
cm = plt.cm.viridis(np.linspace(0, 1, len(IMG)))
for p, col in zip(IMG, cm):
    m = cubes[p]["d"][:, 0].mean(0)
    axs[0].plot(ax1 / RSUN, m[iy], color=col, label=f"{cubes[p]['f'][0]:.0f} MHz")
    axs[1].plot(ax1 / RSUN, m[n // 2], color=col, label=f"{cubes[p]['f'][0]:.0f} MHz")
for a, t in zip(axs, [f"through the west-limb source (y = {YS:+.0f}\")", "through the Sun's centre (y = 0)"]):
    a.axvline(-1, color="grey", ls=":"); a.axvline(1, color="grey", ls=":")
    a.axhspan(0.6, 1.8, color="green", alpha=0.1)
    a.set_yscale("log"); a.set_ylim(0.05, 30); a.grid(alpha=0.3)
    a.set_xlabel("x (R_sun), solar west to the right"); a.set_ylabel("T_B (MK), mean of 28 x 10 s"); a.set_title(t)
axs[1].legend(fontsize=7, ncol=2)
fig.suptitle("East-west cuts of the mean maps (first channel of each pair). Dotted: optical limb. "
             "Green band: quiet-Sun range of the QA (0.6-1.8 MK).")
save(fig, "equator_cuts")

# ------------------------------------------------------------------ disk vs source, every channel
rows = []
for p in IMG:
    for c in (0, 1):
        m = cubes[p]["d"][:, c].mean(0)
        dm = disk_mask(m)
        above = ax1[m[n // 2] > 0.5 * np.nanmedian(m[R < 0.5 * RSUN])]
        rows.append((cubes[p]["f"][c], np.nanmedian(m[R < 0.5 * RSUN]), np.nanmax(m[src_mask(m)]),
                     (above.max() - above.min()) / (2 * RSUN), dm.sum()))
rows = np.array(rows)
fig, axs = plt.subplots(1, 3, figsize=(15, 4.2), constrained_layout=True)
axs[0].plot(rows[:, 0], rows[:, 1], "o-", label="disk: median inside 0.5 R_sun")
axs[0].plot(rows[:, 0], rows[:, 2], "s-", color="C3", label="west-limb source: peak")
axs[0].axhspan(0.6, 1.8, color="green", alpha=0.15, label="quiet-Sun range of the QA")
axs[0].set_yscale("log"); axs[0].set_ylabel("T_B (MK)"); axs[0].legend(fontsize=8)
axs[0].set_title("Disk and compact source")
axs[1].plot(rows[:, 0], rows[:, 3], "o-"); axs[1].axhline(1, color="grey", ls=":")
axs[1].set_ylabel("diameter above half the disk level (optical diameters)"); axs[1].set_title("Disk size along y = 0")
axs[2].plot(rows[:, 0], rows[:, 2] / rows[:, 1], "o-", color="C3"); axs[2].set_yscale("log")
axs[2].set_ylabel("source / disk"); axs[2].set_title("Contrast")
for a in axs:
    a.set_xlabel("frequency (MHz)"); a.grid(alpha=0.3)
fig.suptitle("Disk and compact source in every channel (mean of the scan)")
save(fig, "disk_and_source_brightness")

# ------------------------------------------------------------------ time series: source and disk
fig, axs = plt.subplots(1, 2, figsize=(15, 4.6), constrained_layout=True, sharex=True)
for p, col in zip(IMG, cm):
    d = cubes[p]["d"][:, 0]
    pk = np.array([np.nanmax(fr[src_mask(fr)]) for fr in d])
    dk = np.array([np.nanmedian(fr[R < 0.5 * RSUN]) for fr in d])
    axs[0].plot(tsec, pk, "o-", ms=3, color=col, label=f"{cubes[p]['f'][0]:.0f} MHz")
    axs[1].plot(tsec, dk, "o-", ms=3, color=col)
axs[0].set_yscale("log"); axs[0].set_ylabel("peak T_B of the west-limb source (MK)")
axs[1].set_ylabel("median T_B inside 0.5 R_sun (MK)"); axs[1].axhspan(0.6, 1.8, color="green", alpha=0.1)
for a in axs:
    a.set_xlabel("seconds after 04:16:55 UT"); a.grid(alpha=0.3)
axs[0].legend(fontsize=7, ncol=3); axs[0].set_title("Compact source, every 10 s map")
axs[1].set_title("Disk, every 10 s map")
fig.suptitle("Time series over the scan (first channel of each pair)")
save(fig, "brightness_over_time")

# ------------------------------------------------------------------ the 28 frames at 217.59 MHz
d = cubes["169-170"]["d"][:, 1]
fig, axs = plt.subplots(4, 7, figsize=(16, 9.6), constrained_layout=True)
for i, a in enumerate(axs.flat):
    im = mapax(a, d[i], f"{cubes['169-170']['t'][i][8:10]}:{cubes['169-170']['t'][i][10:12]}:"
               f"{cubes['169-170']['t'][i][12:14]}  peak {np.nanmax(d[i]):.0f} MK")
    a.set_xticks([]); a.set_yticks([])
fig.colorbar(im, ax=axs, shrink=0.5, label="T_B (MK), jet 0-1.6")
fig.suptitle("All 28 maps of 10 s at 217.59 MHz. The disk stays; the compact source changes from map to map.")
save(fig, "frames_217MHz")
d = cubes["169-170"]["d"][:, 0]
fig, axs = plt.subplots(4, 7, figsize=(16, 9.6), constrained_layout=True)
for i, a in enumerate(axs.flat):
    im = mapax(a, d[i], f"{cubes['169-170']['t'][i][8:10]}:{cubes['169-170']['t'][i][10:12]}:"
               f"{cubes['169-170']['t'][i][12:14]}  peak {np.nanmax(d[i]):.0f} MK")
    a.set_xticks([]); a.set_yticks([])
fig.colorbar(im, ax=axs, shrink=0.5, label="T_B (MK), jet 0-1.6")
fig.suptitle("The same 28 maps at 216.31 MHz, the other channel of the pair.")
save(fig, "frames_216MHz")
# sharpness of every map: rms of the disk after removing a 5-pixel smooth version (fine structure)
from scipy.ndimage import uniform_filter
fig, ax = plt.subplots(figsize=(11, 4), constrained_layout=True)
for c, col in ((0, "C0"), (1, "C3")):
    dd = cubes["169-170"]["d"][:, c]
    sharp = [np.nanstd((fr - uniform_filter(fr, 5))[R < RSUN]) for fr in dd]
    ax.plot(tsec, sharp, "o-", color=col, label=f"{cubes['169-170']['f'][c]:.2f} MHz")
ax.set_xlabel("seconds after 04:16:55 UT"); ax.set_ylabel("fine structure on the disk (MK rms)")
ax.grid(alpha=0.3); ax.legend()
ax.set_title("How much fine structure each 10 s map has on the disk, both channels of the 216/217 MHz pair")
save(fig, "fine_structure_over_time")
# the same in every band, each divided by its median before the burst: one band or all of them?
fig, axs = plt.subplots(1, 2, figsize=(16, 4.6), constrained_layout=True)
cm = plt.get_cmap("viridis")
pre = tsec < 175                       # before 04:19:50
for j, p in enumerate(IMG):
    dd = cubes[p]["d"][:, 0]
    sharp = np.array([np.nanstd((fr - uniform_filter(fr, 5))[R < RSUN]) for fr in dd])
    disk = np.array([np.nanmedian(fr[R < 0.8 * RSUN]) for fr in dd])
    col = cm(j / max(1, len(IMG) - 1))
    axs[0].plot(tsec, sharp / np.median(sharp[pre]), "o-", ms=3, color=col, label=f"{cubes[p]['f'][0]:.0f} MHz")
    axs[1].plot(tsec, disk / np.median(disk[pre]), "o-", ms=3, color=col)
for a, t in zip(axs, ("fine structure on the disk", "disk median brightness")):
    a.axvspan(180, 190, color="0.85", zorder=0)
    a.text(185, a.get_ylim()[1], "solar burst\n04:19:55", ha="center", va="top", fontsize=8)
    a.set_xlabel("seconds after 04:16:55 UT"); a.set_ylabel(f"{t} / its median before 04:19:50")
    a.grid(alpha=0.3)
axs[0].legend(fontsize=7, ncol=2)
axs[0].set_title("Fine structure of each 10 s map, every band (first channel of each pair)")
axs[1].set_title("Disk median of each 10 s map, every band")
save(fig, "fine_structure_all_bands")

# ------------------------------------------------------------------ channel ratio
def ratio_series(p, sel):
    a, b = cubes[p]["d"][:, 0], cubes[p]["d"][:, 1]
    out = []
    for fa, fb in zip(a, b):
        msk = sel(fa)
        out.append(np.nansum(fb[msk]) / np.nansum(fa[msk]) if msk.any() else np.nan)
    return np.array(out)


def expected(p):
    f0, f1 = cubes[p]["f"]
    return (f1 / f0) ** 0.0, (f1 / f0) ** 1.0           # quiet Sun: T_B ~ flat to 1/f; flux ~ f^0..f^1 (QA pair.spectral_index)


fig, axs = plt.subplots(2, 2, figsize=(15, 9), constrained_layout=True)
cm2 = plt.cm.viridis(np.linspace(0, 1, len(IMG)))
for p, col in zip(IMG, cm2):
    lab = f"{cubes[p]['f'][0]:.0f}/{cubes[p]['f'][1]:.0f} MHz"
    axs[0, 0].plot(tsec, ratio_series(p, disk_mask), "o-", ms=3, color=col, label=lab)
    axs[0, 1].plot(tsec, ratio_series(p, lambda m: src_mask(m)), "o-", ms=3, color=col, label=lab)
for a, t in zip(axs[0], ["disk only (compact source excluded)", "compact west-limb source only"]):
    a.axhspan(0.95, 1.065, color="green", alpha=0.12); a.axhline(1, color="k", lw=0.5)
    a.set_ylabel("higher / lower channel (sum of T_B)"); a.set_xlabel("seconds after 04:16:55 UT")
    a.set_title(f"Ratio of the two channels of each pair: {t}"); a.grid(alpha=0.3)
axs[0, 0].legend(fontsize=7, ncol=3)
# ratio map at 217
a, b = cubes["169-170"]["d"][:, 0].mean(0), cubes["169-170"]["d"][:, 1].mean(0)
r = np.where(disk_mask(a) | src_mask(a), b / a, np.nan)
im = axs[1, 0].imshow(r, origin="lower", extent=ext, cmap="RdBu_r", vmin=0.7, vmax=1.3, rasterized=True)
axs[1, 0].add_patch(Circle((0, 0), RSUN, fill=False, color="k", lw=0.6))
axs[1, 0].set_xlim(-2000, 2000); axs[1, 0].set_ylim(-2000, 2000)
fig.colorbar(im, ax=axs[1, 0], label="217.59 / 216.31 MHz")
axs[1, 0].set_title(f"Ratio map 217.59 / 216.31 MHz (mean maps, on the Sun). Median on the disk "
                    f"{np.nanmedian(r[disk_mask(a)]):.3f}, on the source {np.nanmedian(r[src_mask(a)]):.3f}")
# disk flux per channel
fl = [(c_f, np.nansum(cubes[p]["d"][:, c].mean(0)[disk_mask(cubes[p]["d"][:, c].mean(0))]) * (c_f / 100) ** 2)
      for p in IMG for c, c_f in enumerate(cubes[p]["f"])]
fl = np.array(fl)
axs[1, 1].plot(fl[:, 0], fl[:, 1] / fl[:, 1].max(), "o")
for p in IMG:
    i0 = [i for i, v in enumerate(fl[:, 0]) if v in cubes[p]["f"]]
    axs[1, 1].plot(fl[i0, 0], fl[i0, 1] / fl[:, 1].max(), "-", color="C0")
axs[1, 1].set_xlabel("frequency (MHz)"); axs[1, 1].set_ylabel("disk flux (sum of T_B x f^2), normalised")
axs[1, 1].set_title("Disk flux of every channel; the line joins the two channels of a pair"); axs[1, 1].grid(alpha=0.3)
fig.suptitle("The two channels of a pair, 1.28 MHz apart, should see the same Sun "
             "(QA I05 pass range 0.95-1.065 shaded)")
save(fig, "channel_ratio")

# ------------------------------------------------------------------ QA, final, per check
def load_qa(d):
    rows = {}
    for p in IMG:
        f = d / p / "qa.json"
        if f.exists():
            rows[p] = json.load(open(f))["results"]
    return rows


qa_new, qa_old = load_qa(Q / "qa"), load_qa(Q / "qa_2026-12-21")
ids = sorted({e["id"] for v in qa_new.values() for e in v}, key=lambda s: (s[0], int(s[1:])))
TITLE = {e["id"]: e["title"] for v in list(qa_new.values()) + list(qa_old.values()) for e in v}
fig, axs = plt.subplots(1, 2, figsize=(16, 7), constrained_layout=True, sharey=True)
for a, (lab, qa) in zip(axs, [("21 Dec (old checks)", qa_old), ("29 Dec (fixed checks)", qa_new)]):
    for i, tid in enumerate(ids):
        for j, p in enumerate(IMG):
            c = Counter(status(e) for e in qa.get(p, []) if e["id"] == tid)
            if not c:
                continue
            s = next(x for x in ("error", "fail", "warn", "burst", "pass", "skip") if c[x])
            a.add_patch(plt.Rectangle((j, i), 0.95, 0.9, color=COL[s]))
            if s in ("fail", "warn", "error", "burst"):
                a.text(j + 0.47, i + 0.45, str(c[s]), ha="center", va="center", fontsize=6)
    for j, p in enumerate(IMG):
        if p not in qa:
            a.text(j + 0.47, len(ids) / 2, "not imaged on 21 Dec\n(P-AIRCARS uv-taper crash)", rotation=90,
                   ha="center", va="center", fontsize=8, color="0.3")
    a.set_xlim(0, len(IMG)); a.set_ylim(0, len(ids))
    a.set_xticks([j + 0.47 for j in range(len(IMG))])
    a.set_xticklabels([f"{cubes[p]['f'][0]:.0f}" for p in IMG], fontsize=7); a.set_xlabel("MHz")
    a.set_yticks([i + 0.45 for i in range(len(ids))]); a.set_yticklabels([TITLE.get(t, t) for t in ids], fontsize=7)
    a.set_title(lab)
axs[1].legend(handles=[Patch(color=v, label=LAB[k]) for k, v in COL.items()], loc="upper left",
              bbox_to_anchor=(1, 1), fontsize=8)
fig.suptitle("Worst result of each QA check per band, before and after the fixed checks. Number: failing or warning maps. "
             "Grey: skipped (needs files deleted at the clean-up).")
save(fig, "qa_verdicts")

# ------------------------------------------------------------------ measured QA quantities vs limits
spec = [("I01", "peak brightness check (MK)", True), ("I07", "emission centre offset (R_sun)", False),
        ("I04", "polarisation leakage", False), ("I05", "pair flux ratio", False),
        ("I03", "dynamic range", True), ("I02", "disk flux (kJy)", True)]
fig, axs = plt.subplots(2, 6, figsize=(20, 7.5), constrained_layout=True)
for col_i, (tid, lab, logy) in enumerate(spec):
    for row_i, (rl, qa) in enumerate([("21 Dec", qa_old), ("29 Dec", qa_new)]):
        a = axs[row_i, col_i]
        for p in IMG:
            for e in qa.get(p, []):
                if e["id"] != tid or not isinstance(e["value"], (int, float)) or "Q/U" in e["where"]:
                    continue
                f = cubes[p]["f"][0] + np.random.uniform(-0.6, 0.6)
                a.scatter(f, e["value"], s=7, color=COL[status(e)])
        if logy:
            a.set_yscale("log")
        a.set_title(f"{TITLE.get(tid, tid)}, {rl}", fontsize=9); a.set_ylabel(lab, fontsize=8); a.grid(alpha=0.3)
        a.set_xlabel("MHz", fontsize=8)
    lo = min(axs[0, col_i].get_ylim()[0], axs[1, col_i].get_ylim()[0])
    hi = max(axs[0, col_i].get_ylim()[1], axs[1, col_i].get_ylim()[1])
    axs[0, col_i].set_ylim(lo, hi); axs[1, col_i].set_ylim(lo, hi)
fig.suptitle("Measured QA quantities, one point per 10 s map, coloured by result "
             "(green pass, orange warning, blue burst frame: solar, kept, red fail). Top: 21 Dec checks; bottom: fixed checks.")
save(fig, "qa_values")

# ------------------------------------------------------------------ receiver gains per coarse channel
from astropy.io import fits
fig, ax = plt.subplots(figsize=(12, 4), constrained_layout=True)
for f, lab, mk in ((Q / "raw/1093148224.metafits", "Sun 1093148224", "o"),
                   (S / "qs/1093159024/raw/1093159024.metafits", "Cen A 1093159024", "s")):
    h = fits.open(f); ch = [int(x) for x in h[0].header["CHANNELS"].split(",")]
    g = np.array(h[1].data["Gains"], float)
    ax.plot(ch, np.median(g, 0), mk + "-", label=f"{lab} (attenuation {h[0].header.get('ATTEN_DB')} dB)")
for p in ("169", "170"):
    ax.axvline(int(p), color="red", lw=0.6)
ax.set_xlabel("coarse channel"); ax.set_ylabel("digital gain (median over tiles)"); ax.grid(alpha=0.3)
ax.legend(); ax.set_title("Receiver digital gains per coarse channel, Sun and Cen A (red: 169, 170)")
save(fig, "receiver_gains_sun_cenA")

# ------------------------------------------------------------------ why the three lowest pairs crash
# P-AIRCARS utils/imaging.py calc_uvtaper: histogram of |uv| with bins of 1.22 / (Sun diameter) wavelengths;
# it takes the first bin with fewer than 1 % of the fullest bin, and crashes (IndexError) if there is none.
from astropy.time import Time
from astropy.coordinates import get_sun, EarthLocation
import astropy.units as u
h = fits.open(Q / "raw/1093148224.metafits"); t = h[1].data; t = t[t["Pol"] == "X"]
E, N, H = t["East"], t["North"], t["Height"]
lat = np.deg2rad(-26.703319)
loc = EarthLocation(lat=-26.703319 * u.deg, lon=116.67081 * u.deg, height=377 * u.m)
tm = Time("2014-08-27T04:19:15"); sun = get_sun(tm)
ha = (tm.sidereal_time("apparent", loc.lon) - sun.ra).rad; dec = sun.dec.rad
Xl, Yl, Zl = -np.sin(lat) * N + np.cos(lat) * H, E, np.cos(lat) * N + np.sin(lat) * H
i, j = np.triu_indices(len(E), 1)
bx, by, bz = Xl[j] - Xl[i], Yl[j] - Yl[i], Zl[j] - Zl[i]
uu = np.sin(ha) * bx + np.cos(ha) * by
vv = -np.sin(dec) * np.cos(ha) * bx + np.sin(dec) * np.sin(ha) * by + np.cos(dec) * bz
rr = np.concatenate([np.hypot(uu, vv), np.zeros(len(E))])
fig, axs = plt.subplots(2, 6, figsize=(20, 6.5), constrained_layout=True, sharey=True)
fl = [80.64, 89.60, 98.56, 108.80, 120.31, 133.12, 145.91, 161.28, 179.19, 197.12, 217.59, 240.63]
for a, f in zip(axs.flat, fl):
    lam = 3e8 / (f * 1e6); dia = 32 + 2.2 * (f / 1e3) ** -0.6
    bin_m = 1.22 / np.deg2rad(dia / 60) * lam
    cnt, edges = np.histogram(rr, bins=np.linspace(rr.min(), rr.max(), int(rr.max() / bin_m)))
    ok = np.any(cnt < 0.01 * cnt.max())
    a.bar(edges[:-1], cnt, width=np.diff(edges), align="edge", color="C0" if ok else "C3", edgecolor="k")
    a.axhline(0.01 * cnt.max(), color="k", ls="--", lw=1); a.set_yscale("log")
    a.set_title(f"{f:.1f} MHz: {len(cnt)} bins of {bin_m:.0f} m\n" + ("a bin below 1 %: taper found" if ok
                else "no bin below 1 %: crashed; patch: longest baseline"), fontsize=8, color="k" if ok else "C3")
    a.set_xlabel("baseline |uv| (m)", fontsize=8)
axs[0, 0].set_ylabel("baselines"); axs[1, 0].set_ylabel("baselines")
fig.suptitle("P-AIRCARS calc_uvtaper (utils/imaging.py:155) for every pair: it needs one histogram bin below "
             "1 % of the fullest (dashed). Baselines rebuilt from the metafits tile positions. "
             "Red: the pairs whose imaging crashed on 21 Dec (IndexError). The patch now takes the longest baseline there.", fontsize=10)
save(fig, "uvtaper_low_bands")
print("RESULTS_OK", flush=True)

# ------------------------------------------------------------------ pair ratio: quiet disk vs with the compact source
import re as _re
fig, axs = plt.subplots(1, 2, figsize=(16, 4.8), constrained_layout=True, sharey=True)
for j, p in enumerate(IMG):
    ev = [e for e in qa_new.get(p, []) if e["id"] == "I05"]
    if not ev:
        continue
    q = np.array([e["value"] for e in ev])
    u = np.array([float(_re.search(r"unclipped \(with compact sources\) ([\d.]+)", e["message"]).group(1))
                  if "unclipped" in e["message"] else np.nan for e in ev])
    col = cm(j / max(1, len(IMG) - 1)); lab = f"{cubes[p]['f'][0]:.0f}/{cubes[p]['f'][1]:.0f} MHz"
    axs[0].plot(tsec[:len(u)], u, "o-", ms=3, color=col, label=lab)
    axs[1].plot(tsec[:len(q)], q, "o-", ms=3, color=col, label=lab)
lo_, hi_ = 0.95, 1.065
for a, t in zip(axs, ("whole map, with the compact (noise-storm) source",
                      "quiet disk only: map clipped at the disk level (what the QA now judges)")):
    a.axhspan(lo_, hi_, color="#2ca02c", alpha=0.12, zorder=0)
    a.axvspan(180, 190, color="0.85", zorder=0)
    a.text(185, 1.17, "solar burst", ha="center", fontsize=8)
    a.set_title(t); a.set_xlabel("seconds after 04:16:55 UT"); a.grid(alpha=0.3)
axs[0].set_ylabel("flux ratio, higher / lower channel of a pair")
axs[1].legend(fontsize=7, ncol=3, loc="lower right")
fig.suptitle("Ratio of the two channels of each pair (1.28 MHz apart). Green band: what the quiet Sun allows. "
             "Left: the noise storm moves it (solar). Right: only 216/217 MHz stays out (instrumental).")
save(fig, "channel_ratio_quiet_vs_all")
