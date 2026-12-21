#!/usr/bin/env python3
"""Fixed-reference test: our data with Rohit's subtraction against Sharma's residual maps.

Our fixed-reference remake: Rohit's calibrated set (base.ms), minus the mean of one
fixed second (03:24:37-03:24:38 UT; Rohit used 03:24:36, flagged in this set),
as his CASA subvs did (20151203_sub_old/239MHz/subvs.last); CASA tclean every
1 s, natural weighting, niter 20000, 50″ (his tclean.last). Frames cropped to
200² around the Sun (data/weakbursts/F_crop_sun.npz).

If this reproduces Sharma's residual maps (large-scale structure, growing noise,
the same detections), the difference between his maps and our running-median
remakes comes from the subtraction.

    python scripts/weakbursts_fixedref.py   # writes figures/weakbursts/fixedref_vs_sharma.{json,png,svg}
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.ndimage import rotate

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from solarburst.bursts import detect  # noqa: E402
from solarburst.maps import load_sub_cube  # noqa: E402
from weakbursts_routeB import PAPER, rot_xy, sigma_off  # noqa: E402

FIX = ROOT / "data/weakbursts/F_crop_sun.npz"
CMP = ROOT / "data/weakbursts/routeB_vs_paper.npz"
OUT = ROOT / "figures/weakbursts"
ANGLE = 20.0
CELL = 50.0
T0 = datetime(2015, 12, 3, 3, 24, 33)  # first whole second with data
RSUN = 973.0


def to_sharma(img):
    a = np.nan_to_num(img)
    m = rotate(np.ones_like(a), ANGLE, reshape=False, order=0)
    a = rotate(a, ANGLE, reshape=False, order=1)
    a[m < 0.5] = np.nan
    return a


def corr(a, b, mask):
    ok = mask & np.isfinite(a) & np.isfinite(b)
    return float(np.corrcoef(a[ok], b[ok])[0, 1]) if ok.sum() > 50 else np.nan


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    z = np.load(FIX, allow_pickle=True)
    F = z["cube"].astype(np.float32)
    idx = z["idx"].astype(int)
    bmaj, bmin = z["bmaj"].astype(float), z["bmin"].astype(float)
    good = np.isfinite(bmaj) & (bmaj > 1e-6)
    F[~good] = np.nan
    tF = [T0 + timedelta(seconds=int(k)) for k in idx]
    s = load_sub_cube(PAPER)
    tA_all = [datetime.combine(T0.date(), datetime.strptime(t, "%H:%M:%S").time()) for t in s["times"]]
    lookup = {t: i for i, t in enumerate(tA_all)}
    pairs = [(k, lookup[t]) for k, t in enumerate(tF) if t in lookup]
    kF = np.array([p[0] for p in pairs])
    kA = np.array([p[1] for p in pairs])
    F, tF = F[kF], [tF[k] for k in kF]
    A = s["cube"][kA]
    Fr = np.stack([to_sharma(f) for f in F])
    n = A.shape[1]
    yy, xx = np.mgrid[0:n, 0:n]
    r = np.hypot(xx - (n - 1) / 2, yy - (n - 1) / 2) * CELL
    disk = r < 2500
    c_same = np.array([corr(A[i], Fr[i], disk) for i in range(len(A))])
    c_lag = np.array([corr(A[i], Fr[min(i + 30, len(A) - 1)], disk) for i in range(len(A))])
    c_rms = corr(np.nanstd(A, 0), np.nanstd(Fr, 0), disk)
    sigA = np.array([sigma_off(f, CELL) for f in A])
    sigF = np.array([sigma_off(f, CELL) for f in F])
    zc = np.load(CMP, allow_pickle=True)
    sigB1 = zc["sigB1"]

    dA = detect(A, bmaj_deg=s["bmaj_deg"], bmin_deg=s["bmin_deg"], cell_arcsec=CELL, min_pix="psf", floor=1.0)
    dF = detect(F, bmaj_deg=float(np.nanmedian(bmaj[good])), bmin_deg=float(np.nanmedian(bmin[good])),
                cell_arcsec=CELL, min_pix="psf", floor=1e-6)
    sec = lambda t: (t - T0).total_seconds()  # noqa: E731
    tAs = np.array([sec(tA_all[i]) for i in kA])
    beam = 3600 * s["bmaj_deg"]
    matched = 0
    for e in dA.events:
        for f in dF.events:
            if abs(f["frame"] - e["frame"]) > 1:
                continue
            x, y = rot_xy(f["x_arcsec"], f["y_arcsec"], ANGLE)
            if np.hypot(x - e["x_arcsec"], y - e["y_arcsec"]) <= beam:
                matched += 1
                break
    res = {
        "frames_compared": len(pairs),
        "beam_arcmin_fixedref": [float(np.nanmedian(bmaj[good])) * 60, float(np.nanmedian(bmin[good])) * 60],
        "beam_arcmin_sharma": [s["bmaj_deg"] * 60, s["bmin_deg"] * 60],
        "frame_corr_median": float(np.nanmedian(c_same)),
        "frame_corr_lag30s_median": float(np.nanmedian(c_lag)),
        "rms_map_corr": c_rms,
        "noise_growth_sharma": float(np.nanpercentile(sigA, 95) / np.nanpercentile(sigA, 5)),
        "noise_growth_fixedref": float(np.nanpercentile(sigF, 95) / np.nanpercentile(sigF, 5)),
        "events_sharma": len(dA.events),
        "events_fixedref": len(dF.events),
        "sharma_events_matched_in_fixedref": matched,
        "event_times_sharma_s": sorted(float(tAs[e["frame"]]) for e in dA.events),
        "event_times_fixedref_s": sorted(float(tAs[e["frame"]]) for e in dF.events),
    }
    print(json.dumps({k: v for k, v in res.items() if not k.startswith("event_times")}, indent=1))
    (OUT / "fixedref_vs_sharma.json").write_text(json.dumps(res, indent=1) + "\n")

    ext = [-(n - 1) / 2 * CELL, (n - 1) / 2 * CELL] * 2
    fig, ax = plt.subplots(2, 3, figsize=(15.5, 10))
    k = int(np.argmin(np.abs(tAs - 100)))
    for j, (img, unit, title) in enumerate(((A[k], "K", "a  Sharma's residual map"),
                                            (Fr[k], "Jy/beam", "b  Our fixed-reference remake"))):
        im = ax[0, j].imshow(img, origin="lower", extent=ext, cmap="coolwarm",
                             vmin=-np.nanpercentile(np.abs(img), 99.5), vmax=np.nanpercentile(np.abs(img), 99.5),
                             rasterized=True)
        plt.colorbar(im, ax=ax[0, j], label=unit, shrink=0.8)
        ax[0, j].add_patch(plt.Circle((0, 0), RSUN, fill=False, color="k", lw=0.8))
        ax[0, j].set_xlim(-2500, 2500)
        ax[0, j].set_ylim(-2500, 2500)
        ax[0, j].set_xlabel("x from Sun centre (arcsec)")
        ax[0, j].set_ylabel("y (arcsec)")
        ax[0, j].set_title(f"{title}, {tF[k]:%H:%M:%S} UT\n(solar north up, 50″ pixels; black = optical limb)", fontsize=10)
    ax[0, 2].plot(tAs, c_same, lw=0.8, color="k", label="same second")
    ax[0, 2].plot(tAs, c_lag, lw=0.8, color="0.6", label="ours 30 s later (control)")
    ax[0, 2].set_ylim(-0.2, 1)
    ax[0, 2].set_xlabel("time from 03:24:33 UT (s)")
    ax[0, 2].set_ylabel("correlation within 2500″ of Sun centre")
    ax[0, 2].legend(fontsize=8)
    ax[0, 2].set_title(f"c  Sharma's map against ours, frame by frame\nmedian {res['frame_corr_median']:.2f} "
                       f"(control {res['frame_corr_lag30s_median']:.2f})", fontsize=10)

    ax[1, 0].plot(tAs, sigA / np.nanmedian(sigA), lw=0.9, color="tab:green", label="Sharma's residual maps")
    ax[1, 0].plot(tAs, sigF / np.nanmedian(sigF), lw=0.9, color="tab:purple", label="our fixed-reference remake")
    tB1 = 0.25 + np.arange(len(sigB1))
    ax[1, 0].plot(tB1, sigB1 / np.nanmedian(sigB1), lw=0.7, color="tab:red", label="our CASA remake (running median, 1 s)")
    ax[1, 0].set_ylim(0, 3)
    ax[1, 0].set_xlabel("time from 03:24:33 UT (s)")
    ax[1, 0].set_ylabel("off-Sun rms / its median")
    ax[1, 0].legend(fontsize=8)
    ax[1, 0].set_title("d  Off-Sun noise per frame", fontsize=10)

    im = ax[1, 1].imshow(np.nanstd(Fr, 0), origin="lower", extent=ext, cmap="inferno", rasterized=True)
    plt.colorbar(im, ax=ax[1, 1], label="Jy/beam", shrink=0.8)
    ax[1, 1].add_patch(plt.Circle((0, 0), RSUN, fill=False, color="c", lw=0.8))
    ax[1, 1].set_xlim(-2500, 2500)
    ax[1, 1].set_ylim(-2500, 2500)
    ax[1, 1].set_xlabel("x from Sun centre (arcsec)")
    ax[1, 1].set_title(f"e  Our fixed-reference remake: rms over time\n(compare panel a of routeB_vs_paper; "
                       f"correlation with Sharma's {c_rms:.2f})", fontsize=10)

    bins = np.arange(0, 300, 10)
    ax[1, 2].hist(res["event_times_sharma_s"], bins=bins, histtype="step", color="tab:green", lw=1.4,
                  label=f"Sharma's residual maps ({len(dA.events)})")
    ax[1, 2].hist(res["event_times_fixedref_s"], bins=bins, histtype="step", color="tab:purple", lw=1.4,
                  label=f"our fixed-reference remake ({len(dF.events)})")
    ax[1, 2].set_xlabel("time from 03:24:33 UT (s)")
    ax[1, 2].set_ylabel("detected bursts per 10 s")
    ax[1, 2].legend(fontsize=8)
    ax[1, 2].set_title(f"f  Detected bursts in time (same detector)\n{matched} of Sharma's found in ours "
                       "(±1 s, one beam)", fontsize=10)
    fig.suptitle("240 MHz, scan 1133148288, 3 December 2015: our data with Rohit's fixed-reference subtraction "
                 "against Sharma's residual maps", fontsize=12)
    fig.tight_layout()
    for e in ("png", "svg"):
        fig.savefig(OUT / f"fixedref_vs_sharma.{e}", dpi=110)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
