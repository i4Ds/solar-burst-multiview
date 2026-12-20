#!/usr/bin/env python3
"""Our CASA remake against Sharma's residual maps: scan 1133148288 at 240 MHz.

A = Sharma's residual maps Tb_20151203_187-188_sub.p (T_B in K, 1 s, 200² × 50″,
    Sun at the centre; 50″ from Rohit's tclean.last and his own frame plots).
B = our CASA residual frames (Jy/beam, 0.5 s, 50″), cropped on calculon to
    120² around the Sun (crop_frames.py ... 60 -39 -2). The MS phase centre is
    not on the Sun: in Rohit's published image of this scan the disk centroid
    is 1945″ east and 108″ south of the image centre (39, 2 pixels).
B1 = B averaged over pairs of frames, the cadence of A.

All cubes go through solarburst.bursts.detect (6σ in time, 5σ_map, a size
rule). Units differ (K vs Jy/beam), so peaks are compared in σ_map.

    python scripts/weakbursts_routeB.py    # writes figures/weakbursts/routeB_vs_paper.json, data/weakbursts/routeB_vs_paper.npz
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter, rotate, zoom

from solarburst.bursts import detect
from solarburst.maps import load_sub_cube

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "data/sharma2022/20151203_MWA/Tb_new/Tb_20151203_187-188_sub.p"
BCROP = ROOT / "data/weakbursts/B_crop_sun.npz"
OUT = ROOT / "figures/weakbursts"
T0_B = datetime(2015, 12, 3, 3, 24, 33, 250000)  # centre of MS integration 0
CELL_A, CELL_B = 50.0, 50.0
RULES = (3, "psf", "beam")
DT_MATCH = 1.5  # s; A is labelled by whole seconds, the best frame is often one off


def load_B():
    z = np.load(BCROP, allow_pickle=True)
    return (z["cube"].astype(np.float32), [T0_B + timedelta(seconds=0.5 * int(i)) for i in z["idx"]],
            float(np.nanmedian(z["bmaj"])), float(np.nanmedian(z["bmin"])))


def load_A(t_first, t_last):
    s = load_sub_cube(PAPER)
    day = t_first.date()
    times = [datetime.combine(day, datetime.strptime(t, "%H:%M:%S").time()) for t in s["times"]]
    sel = [i for i, t in enumerate(times) if t_first - timedelta(seconds=1) <= t <= t_last + timedelta(seconds=1)]
    return s["cube"][sel], [times[i] for i in sel], s["bmaj_deg"], s["bmin_deg"]


def to_A_grid(img: np.ndarray, angle: float) -> np.ndarray:
    """B (50″, sky orientation, n²) -> A grid (50″, 200²), rotated by ``angle`` (deg, CCW).

    Outside B's field the result is NaN."""
    a = np.nan_to_num(img)
    if CELL_B != CELL_A:
        a = zoom(a, CELL_B / CELL_A, order=1)
    m = np.ones_like(a)
    if angle:
        a = rotate(a, angle, reshape=False, order=1)
        m = rotate(m, angle, reshape=False, order=0)
    a[m < 0.5] = np.nan
    n = a.shape[0]
    out = np.full((200, 200), np.nan, np.float32)
    o = (200 - n) // 2
    out[o : o + n, o : o + n] = a
    return out


def sigma_off(frame: np.ndarray, cell: float, r_arcsec: float = 1800.0) -> float:
    n = frame.shape[0]
    yy, xx = np.mgrid[0:n, 0:n]
    r = np.hypot(xx - (n - 1) / 2, yy - (n - 1) / 2) * cell
    pix = frame[(r > r_arcsec) & np.isfinite(frame)]
    return float(1.4826 * np.median(np.abs(pix - np.median(pix))))


def rot_xy(x, y, deg):
    """Position of a B pixel after scipy.ndimage.rotate(angle=deg) of the image (row = +y)."""
    th = np.radians(deg)
    return x * np.cos(th) + y * np.sin(th), -x * np.sin(th) + y * np.cos(th)


def match(evA, tA, evB, tB_s, t0, angle, radius):
    """Pair each A island-frame with the nearest B island-frame within ``radius`` and ±0.75 s."""
    out = []
    for e in evA:
        t = (tA[e["frame"]] - t0).total_seconds()
        best = None
        for f in evB:
            if abs(tB_s[f["frame"]] - t) > DT_MATCH:
                continue
            xr, yr = rot_xy(f["x_arcsec"], f["y_arcsec"], angle)
            d = float(np.hypot(xr - e["x_arcsec"], yr - e["y_arcsec"]))
            if d <= radius and (best is None or d < best[1]):
                best = (f, d)
        out.append({"A": e, "B": None if best is None else best[0], "dist": None if best is None else best[1]})
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    B, tB, bmajB, bminB = load_B()
    A, tA, bmajA, bminA = load_A(tB[0], tB[-1])
    n2 = (len(B) // 2) * 2
    B1 = 0.5 * (B[0:n2:2] + B[1:n2:2])
    tB1 = [tB[i] + timedelta(seconds=0.25) for i in range(0, n2, 2)]
    sB = np.array([(t - tB[0]).total_seconds() for t in tB])
    sB1 = np.array([(t - tB[0]).total_seconds() for t in tB1])
    print(f"A {len(tA)} frames {tA[0]:%H:%M:%S}-{tA[-1]:%H:%M:%S}, beam {bmajA*60:.2f}'x{bminA*60:.2f}'")
    print(f"B {len(tB)} frames, beam {bmajB*60:.2f}'x{bminB*60:.2f}'; B1 {len(tB1)} frames")

    pair = [int(np.argmin(np.abs(sB1 - (t - tB[0]).total_seconds()))) for t in tA]
    stdA = np.nanstd(A, axis=0)
    stdB1 = np.nanstd(B1[pair], axis=0)
    # orientation: the three brightest bursts of B against the A frame of the same
    # second (±1 frame), large scales removed from A. The rms maps do not constrain it.
    dB = detect(B, bmaj_deg=bmajB, bmin_deg=bminB, cell_arcsec=CELL_B, min_pix="psf", floor=1e-6)
    top = sorted(dB.events, key=lambda e: -e["peak_snr_map"])
    kBs = list(dict.fromkeys(e["frame"] for e in top))[:3]
    sA = np.array([(t - tB[0]).total_seconds() for t in tA])
    scores = {}
    for ang in np.arange(-40, 40.1, 2.0):
        cs = []
        for kB in kBs:
            k0 = int(np.argmin(np.abs(sA - sB[kB])))
            m = to_A_grid(B[kB], ang)
            ok = np.isfinite(m)
            best_k = -1.0
            for kA in (k0 - 1, k0, k0 + 1):
                if 0 <= kA < len(A):
                    a = np.nan_to_num(A[kA])
                    hp = a - gaussian_filter(a, 6)
                    best_k = max(best_k, float(np.corrcoef(hp[ok], m[ok])[0, 1]))
            cs.append(best_k)
        scores[float(ang)] = float(np.mean(cs))
    best = max(scores, key=scores.get)
    print("orientation from frames", kBs, ": best", best, "corr", round(scores[best], 3), "at 0:", round(scores[0.0], 3))

    beam_as = 3600 * max(bmajA, bmajB)
    res = {"angle_best_deg": best, "angle_scores": scores, "rules": {}}
    keep = {}
    for rule in RULES:
        dA = detect(A, bmaj_deg=bmajA, bmin_deg=bminA, cell_arcsec=CELL_A, min_pix=rule, floor=1.0)
        dB = detect(B, bmaj_deg=bmajB, bmin_deg=bminB, cell_arcsec=CELL_B, min_pix=rule, floor=1e-6)
        dB1 = detect(B1, bmaj_deg=bmajB, bmin_deg=bminB, cell_arcsec=CELL_B, min_pix=rule, floor=1e-6)
        mB = match(dA.events, tA, dB.events, sB, tB[0], best, beam_as)
        mB1 = match(dA.events, tA, dB1.events, sB1, tB[0], best, beam_as)
        r = {
            "A_events": len(dA.events), "B_events": len(dB.events), "B1_events": len(dB1.events),
            "A_matched_in_B": sum(m["B"] is not None for m in mB),
            "A_matched_in_B1": sum(m["B"] is not None for m in mB1),
            "A_sigma_map_K": dA.sigma_map, "B_sigma_map_Jy": dB.sigma_map, "B1_sigma_map_Jy": dB1.sigma_map,
            "A_frames_kept": dA.n_frames, "B_frames_kept": dB.n_frames, "B1_frames_kept": dB1.n_frames,
            "A_durations": dA.durations.tolist(), "B_durations": dB.durations.tolist(),
        }
        res["rules"][str(rule)] = r
        print(rule, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items() if "durations" not in k})
        keep[str(rule)] = (dA, dB, dB1, mB1)

    (OUT / "routeB_vs_paper.json").write_text(json.dumps(res, indent=2) + "\n")
    dA, dB, dB1, mB1 = keep["psf"]
    np.savez_compressed(
        ROOT / "data/weakbursts/routeB_vs_paper.npz", A=A, B1=B1, B=B, tA=np.array([t.isoformat() for t in tA]),
        sB=sB, sB1=sB1, pair=np.array(pair), best=best, stdA=stdA, stdB1=stdB1,
        countsA=dA.counts, countsB=dB.counts, countsB1=dB1.counts,
        sigA=np.array([sigma_off(f, CELL_A) for f in A]), sigB=np.array([sigma_off(f, CELL_B) for f in B]),
        sigB1=np.array([sigma_off(f, CELL_B) for f in B1]),
        evA=json.dumps(dA.events), evB=json.dumps(dB.events), evB1=json.dumps(dB1.events), matches=json.dumps(mB1),
        bmA=(bmajA, bminA), bmB=(bmajB, bminB),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
