#!/usr/bin/env python3
"""Our P-AIRCARS run against our CASA remake: scan 1133148288 at 240 MHz.

Both start from Rohit's calibrated measurement set and the same 15 s running-median
residual (Sharma et al. 2022, §4.1), and give one image per 0.5 s integration:

- our CASA remake: Rohit's Cen A calibration, CASA tclean (superuniform, 50″ pixels);
  frames cropped to 120² around the Sun (data/weakbursts/B_crop_sun.npz).
- our P-AIRCARS run: P-AIRCARS intensity self-cal, then WSClean via P-AIRCARS
  (Briggs 0, 26.8″ pixels); frames cropped to 224² around the Sun
  (data/weakbursts/C_crop_sun.npz, crop_frames.py ... 112 6 0 "imaging_C-t*-image.fits").
  The P-AIRCARS images are shifted 2107″ west, 109″ north against their FITS
  headers (fitted on six bright bursts): its self-cal starts from a Gaussian Sun
  at the phase centre (make_qs_model), and this phase centre is ~2000″ off the Sun.
  The crop centre (6, 0) puts the Sun where our CASA crop has it.

Both are in sky orientation (celestial north up). Same detector for both
(solarburst.bursts.detect: 6σ in time, 5σ_map, PSF size rule, §4.3). Events
match when they are in the same 0.5 s frame and closer than one CASA beam.

    python scripts/weakbursts_paircars.py   # writes figures/weakbursts/paircars_vs_casa.{json,png,svg}
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from solarburst.bursts import detect

ROOT = Path(__file__).resolve().parents[1]
CASA = ROOT / "data/weakbursts/B_crop_sun.npz"
import os  # noqa: E402

# WB_PAIR=sun: the rerun with the phase centre moved to the Sun first
# (P-AIRCARS move_to_sun; crop_frames.py ... 112 4 -4 on the _sun frames).
SFX = "_sun" if os.environ.get("WB_PAIR") == "sun" else ""
PAIR = ROOT / ("data/weakbursts/C_sun_crop_sun.npz" if SFX else "data/weakbursts/C_crop_sun.npz")
OUT = ROOT / "figures/weakbursts"
CELL_CASA, CELL_PAIR = 50.0, 26.8
RSUN = 973.0
RULE = "psf"


def load(path):
    z = np.load(path, allow_pickle=True)
    cube = z["cube"].astype(np.float32)
    idx = z["idx"].astype(int)
    bmaj, bmin = z["bmaj"].astype(float), z["bmin"].astype(float)
    good = np.isfinite(bmaj) & (bmaj > 1e-6)
    empty = ~good | ~np.isfinite(cube).any(axis=(1, 2)) | (np.nanmax(np.abs(cube), axis=(1, 2)) == 0)
    cube[empty] = np.nan
    return cube, idx, float(np.median(bmaj[good])), float(np.median(bmin[good])), empty


def sigma_off(frame, cell, r_arcsec=1800.0):
    n = frame.shape[0]
    yy, xx = np.mgrid[0:n, 0:n]
    r = np.hypot(xx - (n - 1) / 2, yy - (n - 1) / 2) * cell
    pix = frame[(r > r_arcsec) & np.isfinite(frame)]
    if pix.size == 0:
        return np.nan
    return float(1.4826 * np.median(np.abs(pix - np.median(pix))))


def match(ev1, ev2, radius):
    out = []
    for e in ev1:
        best = None
        for f in ev2:
            if f["frame"] != e["frame"]:
                continue
            d = float(np.hypot(f["x_arcsec"] - e["x_arcsec"], f["y_arcsec"] - e["y_arcsec"]))
            if d <= radius and (best is None or d < best[1]):
                best = (f, d)
        out.append(None if best is None else best)
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    B, iB, bmajB, bminB, emB = load(CASA)
    C, iC, bmajC, bminC, emC = load(PAIR)
    assert (iB == np.arange(len(iB))).all() and (iC == np.arange(len(iC))).all(), "frame index gaps"
    n = min(len(B), len(C))
    B, C = B[:n], C[:n]
    print(f"CASA {n} frames, {emB[:n].sum()} empty, beam {bmajB*60:.2f}'x{bminB*60:.2f}'")
    print(f"P-AIRCARS {n} frames, {emC[:n].sum()} empty, beam {bmajC*60:.2f}'x{bminC*60:.2f}'")

    dB = detect(B, bmaj_deg=bmajB, bmin_deg=bminB, cell_arcsec=CELL_CASA, min_pix=RULE, floor=1e-6)
    dC = detect(C, bmaj_deg=bmajC, bmin_deg=bminC, cell_arcsec=CELL_PAIR, min_pix=RULE, floor=1e-6)
    radius = 3600 * bmajB
    mBC = match(dB.events, dC.events, radius)
    mCB = match(dC.events, dB.events, radius)
    sigB = np.array([sigma_off(f, CELL_CASA) for f in B])
    sigC = np.array([sigma_off(f, CELL_PAIR) for f in C])
    res = {
        "frames": n,
        "empty_frames": {"casa": int(emB[:n].sum()), "paircars": int(emC[:n].sum())},
        "beam_arcmin": {"casa": [bmajB * 60, bminB * 60], "paircars": [bmajC * 60, bminC * 60]},
        "sigma_map_Jy": {"casa": dB.sigma_map, "paircars": dC.sigma_map},
        "off_sun_sigma_median_Jy": {"casa": float(np.nanmedian(sigB)), "paircars": float(np.nanmedian(sigC))},
        "frames_kept": {"casa": dB.n_frames, "paircars": dC.n_frames},
        "events": {"casa": len(dB.events), "paircars": len(dC.events)},
        "casa_events_found_by_paircars": sum(m is not None for m in mBC),
        "paircars_events_found_by_casa": sum(m is not None for m in mCB),
        "match_radius_arcsec": radius,
        "pairs": [
            {"frame": e["frame"], "casa_xy": [e["x_arcsec"], e["y_arcsec"]], "casa_snr": e["peak_snr_map"],
             "paircars_xy": [m[0]["x_arcsec"], m[0]["y_arcsec"]], "paircars_snr": m[0]["peak_snr_map"], "dist": m[1]}
            for e, m in zip(dB.events, mBC) if m is not None
        ],
    }
    print(json.dumps({k: v for k, v in res.items() if k != "pairs"}, indent=1))
    for p in sorted(res["pairs"], key=lambda p: -p["casa_snr"]):
        print(p)
    (OUT / f"paircars{SFX}_vs_casa.json").write_text(json.dumps(res, indent=2) + "\n")
    figure(B, C, dB, dC, mBC, mCB, sigB, sigC)
    return 0


def figure(B, C, dB, dC, mBC, mCB, sigB, sigC):
    t = 0.5 * np.arange(len(B))
    ext = lambda n, c: [-(n - 1) / 2 * c, (n - 1) / 2 * c, -(n - 1) / 2 * c, (n - 1) / 2 * c]  # noqa: E731

    def disk(ax):
        ax.add_patch(plt.Circle((0, 0), RSUN, fill=False, color="c", lw=1))
        ax.set_xlim(-2500, 2500)
        ax.set_ylim(-2500, 2500)
        ax.set_xlabel("x from Sun centre (arcsec)")
        ax.set_ylabel("y (arcsec)")

    fig, ax = plt.subplots(2, 3, figsize=(15.5, 10))
    for k, (cube, cell, ev, mm, name, col) in enumerate(
        ((B, CELL_CASA, dB.events, mBC, "our CASA remake", "tab:red"),
         (C, CELL_PAIR, dC.events, mCB, "our P-AIRCARS run", "tab:blue"))
    ):
        rms = np.nanstd(cube, 0)
        im = ax[0, k].imshow(rms, origin="lower", extent=ext(cube.shape[1], cell), cmap="gray_r",
                             vmax=np.nanpercentile(rms, 99), rasterized=True)
        plt.colorbar(im, ax=ax[0, k], label="Jy/beam", shrink=0.8)
        for e, m in zip(ev, mm):
            ax[0, k].plot(e["x_arcsec"], e["y_arcsec"], "o", mfc="none", mec=col if m is None else "k",
                          ms=3 + e["peak_snr_map"] / 5)
        disk(ax[0, k])
        ax[0, k].set_title(f"{'ab'[k]}  {name}: rms over {len(cube)} × 0.5 s, {len(ev)} bursts\n"
                           "(black = also found by the other; sky orientation)", fontsize=10)

    # (c) brightest P-AIRCARS burst with the CASA frame of the same 0.5 s as contours
    top = max(dC.events, key=lambda e: e["peak_snr_map"]) if dC.events else None
    if top is not None:
        k = top["frame"]
        im = ax[0, 2].imshow(C[k], origin="lower", extent=ext(C.shape[1], CELL_PAIR), cmap="gray", rasterized=True)
        plt.colorbar(im, ax=ax[0, 2], label="Jy/beam (P-AIRCARS)", shrink=0.8)
        b = B[k]
        if np.isfinite(b).any():
            s = dB.sigma_map
            ax[0, 2].contour(b, levels=[5 * s, 10 * s, 20 * s], colors="r", linewidths=0.9,
                             extent=ext(B.shape[1], CELL_CASA), origin="lower")
        disk(ax[0, 2])
        ax[0, 2].set_xlim(top["x_arcsec"] - 1000, top["x_arcsec"] + 1000)
        ax[0, 2].set_ylim(top["y_arcsec"] - 1000, top["y_arcsec"] + 1000)
        ax[0, 2].set_title(f"c  Brightest P-AIRCARS burst ({top['peak_snr_map']:.0f}σ_map) at {t[k]:.1f} s (grey)\n"
                           "CASA frame of the same 0.5 s: red contours 5, 10, 20σ_map", fontsize=10)

    ax[1, 0].plot(t, sigB / np.nanmedian(sigB), lw=0.7, color="tab:red", label="our CASA remake")
    ax[1, 0].plot(t, sigC / np.nanmedian(sigC), lw=0.7, color="tab:blue", label="our P-AIRCARS run")
    ax[1, 0].set_ylim(0, 3)
    ax[1, 0].set_xlabel("time from 03:24:33.25 UT (s)")
    ax[1, 0].set_ylabel("off-Sun rms / its median")
    ax[1, 0].legend(fontsize=8)
    ax[1, 0].set_title(f"d  Off-Sun noise per frame\nmedian {np.nanmedian(sigB)*1e3:.1f} mJy/beam (CASA), "
                       f"{np.nanmedian(sigC)*1e3:.1f} mJy/beam (P-AIRCARS)", fontsize=10)

    for ev, mm, col, name in ((dB.events, mBC, "tab:red", "our CASA remake"), (dC.events, mCB, "tab:blue", "our P-AIRCARS run")):
        ax[1, 1].scatter([t[e["frame"]] for e in ev], [np.hypot(e["x_arcsec"], e["y_arcsec"]) for e in ev],
                         s=[3 * e["peak_snr_map"] for e in ev], c=col, alpha=0.6,
                         edgecolors=["k" if m is not None else "none" for m in mm], label=f"{name} ({len(ev)})")
    ax[1, 1].axhline(RSUN, color="c", lw=0.8)
    ax[1, 1].set_xlabel("time from 03:24:33.25 UT (s)")
    ax[1, 1].set_ylabel("distance from Sun centre (arcsec)")
    ax[1, 1].legend(fontsize=8)
    ax[1, 1].set_title("e  Detected bursts (6σ in time, 5σ_map, PSF size rule)\n"
                       "marker size ∝ peak / σ_map; black edge = found by both", fontsize=10)

    pairs = [(e, m[0]) for e, m in zip(dB.events, mBC) if m is not None]
    if pairs:
        ax[1, 2].scatter([p[0]["peak_snr_map"] for p in pairs], [p[1]["peak_snr_map"] for p in pairs], color="k")
        lim = max(max(p[0]["peak_snr_map"], p[1]["peak_snr_map"]) for p in pairs) * 1.1
        ax[1, 2].plot([0, lim], [0, lim], color="0.6", lw=0.8)
        ax[1, 2].set_xlim(0, lim)
        ax[1, 2].set_ylim(0, lim)
    ax[1, 2].set_xlabel("peak / σ_map, our CASA remake")
    ax[1, 2].set_ylabel("peak / σ_map, our P-AIRCARS run")
    ax[1, 2].set_title(f"f  Bursts found by both: {len(pairs)}", fontsize=10)

    fig.suptitle("240 MHz, scan 1133148288, 3 December 2015, 03:24:33–03:29:29 UT: residual images, "
                 "our P-AIRCARS run" + (" (phase centre on the Sun)" if SFX else "") + " against our CASA remake", fontsize=12)
    fig.tight_layout()
    for e in ("png", "svg"):
        fig.savefig(OUT / f"paircars{SFX}_vs_casa.{e}", dpi=110)


if __name__ == "__main__":
    raise SystemExit(main())
