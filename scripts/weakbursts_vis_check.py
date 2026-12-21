#!/usr/bin/env python3
"""Visibility-level check of the detected bursts, scan 1133148288 at 240 MHz.

No imager, no CLEAN, no background subtraction: the channel-averaged Stokes I
visibilities of Rohit's calibrated set (base.ms DATA = his CORRECTED_DATA;
scripts/calculon/weakbursts/vis_reduce.py) are phased towards each burst
position and averaged over baselines longer than UVMIN wavelengths (the smooth
disk drops out). A static calibration cannot make a 0.5 s spike, so a real
burst must give a spike at its position and time.

Statistic per burst: s(t) at its time minus the median of s over ±10 s
(excluding ±1.5 s), in units of the robust rms of s over ±30 s (same exclusion).
Controls: the same times at 8 positions two CASA beams away.

Bursts tested:
- our CASA remake and our P-AIRCARS run (events from solarburst.bursts.detect,
  PSF size rule; positions from Sun centre, sky orientation);
- Sharma's residual maps (events from the same detector; his maps are 50″ and
  rotated 20° against the sky, see docs/weak-bursts-paircars-plan.md; his frame
  of second HH:MM:SS covers HH:MM:SS to +1 s).

    python scripts/weakbursts_vis_check.py   # writes figures/weakbursts/vis_check.{json,png,svg}
    WB_PAIR=sun python scripts/weakbursts_vis_check.py   # P-AIRCARS rerun on the Sun: vis_check_sun.*
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from solarburst.bursts import detect  # noqa: E402
from weakbursts_paircars import CASA, CELL_CASA, CELL_PAIR, PAIR, SFX, load  # noqa: E402
from weakbursts_routeB import rot_xy  # noqa: E402

VIS = ROOT / "data/weakbursts/vis_base.npz"
CMP = ROOT / "data/weakbursts/routeB_vs_paper.npz"
OUT = ROOT / "figures/weakbursts"
SUN_IMG = (-39 * 50.0, -2 * 50.0)  # Sun in the CASA image, arcsec from the phase centre (crop_frames -39 -2)
ANGLE_A = 20.0  # Sharma's maps = sky rotated by this (fit, weakbursts_routeB.py)
UVMIN = 100.0
AS = np.pi / 180 / 3600


class Phaser:
    def __init__(self, path):
        z = np.load(path)
        self.vis = z["vis"]
        self.uvw = z["uvw"]
        self.ok = (z["nvalid"] > 0) & (np.hypot(self.uvw[..., 0], self.uvw[..., 1]) > UVMIN)
        self.time = z["time"]
        self.nt = len(self.time)

    def series(self, x, y, sign=1.0):
        """Baseline-averaged real part phased to (x, y) arcsec from Sun centre, sky orientation."""
        xi, yi = SUN_IMG[0] + x, SUN_IMG[1] + y
        l, m = -xi * AS, yi * AS  # image x grows to the west; l grows to the east
        n1 = np.sqrt(1 - l * l - m * m) - 1
        ph = np.exp(sign * 2j * np.pi * (self.uvw[..., 0] * l + self.uvw[..., 1] * m + self.uvw[..., 2] * n1))
        v = np.where(self.ok, (self.vis * ph).real, 0.0)
        n = self.ok.sum(1)
        out = v.sum(1) / np.maximum(n, 1)
        out[n < 0.5 * np.median(n)] = np.nan  # empty or mostly flagged integrations
        return out


def spike(s, k0, k1):
    """Score of samples k0..k1 (inclusive) against ±10 s median and ±30 s robust rms."""
    n = len(s)
    idx = np.arange(n)
    mid = 0.5 * (k0 + k1)
    excl = np.abs(idx - mid) <= 3 + 0.5 * (k1 - k0)
    near = (np.abs(idx - mid) <= 20) & ~excl & np.isfinite(s)
    wide = (np.abs(idx - mid) <= 60) & ~excl & np.isfinite(s)
    if near.sum() < 8 or wide.sum() < 20:
        return np.nan
    med = np.median(s[near])
    r = s[wide] - np.median(s[wide])
    sig = 1.4826 * np.median(np.abs(r))
    if not np.isfinite(s[k0 : k1 + 1]).any():
        return np.nan
    return float((np.nanmean(s[k0 : k1 + 1]) - med) / sig) if sig > 0 else np.nan


def events():
    B, _, bmB, bnB, _ = load(CASA)
    C, _, bmC, bnC, _ = load(PAIR)
    dB = detect(B, bmaj_deg=bmB, bmin_deg=bnB, cell_arcsec=CELL_CASA, min_pix="psf", floor=1e-6)
    dC = detect(C, bmaj_deg=bmC, bmin_deg=bnC, cell_arcsec=CELL_PAIR, min_pix="psf", floor=1e-6)
    z = np.load(CMP, allow_pickle=True)
    evA = json.loads(str(z["evA"]))
    tA = [str(t) for t in z["tA"]]  # ISO, start of each 1 s frame
    out = []
    for e in dB.events:
        out.append(dict(src="casa", k0=e["frame"], k1=e["frame"], x=e["x_arcsec"], y=e["y_arcsec"], snr=e["peak_snr_map"]))
    for e in dC.events:
        out.append(dict(src="paircars", k0=e["frame"], k1=e["frame"], x=e["x_arcsec"], y=e["y_arcsec"], snr=e["peak_snr_map"]))
    return out, evA, tA, 3600 * bmB


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    P = Phaser(VIS)
    t_iso = (np.datetime64("1858-11-17T00:00:00") + (P.time * 1e3).astype("timedelta64[ms]"))
    ev, evA, tA, beam = events()
    for e in evA:
        t0 = np.datetime64(tA[e["frame"]])
        ks = np.where((t_iso >= t0) & (t_iso < t0 + np.timedelta64(1, "s")))[0]
        if ks.size == 0:
            continue
        x, y = rot_xy(e["x_arcsec"], e["y_arcsec"], -ANGLE_A)  # his frame -> sky
        ev.append(dict(src="sharma", k0=int(ks[0]), k1=int(ks[-1]), x=float(x), y=float(y), snr=e["peak_snr_map"]))

    # sign of the phase convention: the brightest CASA burst must be a positive spike
    top = max((e for e in ev if e["src"] == "casa"), key=lambda e: e["snr"])
    sc = {sg: spike(P.series(top["x"], top["y"], sg), top["k0"], top["k1"]) for sg in (1.0, -1.0)}
    sign = max(sc, key=sc.get)
    print("phase sign", sign, sc)

    cache = {}

    def series(x, y):
        key = (round(x, 1), round(y, 1))
        if key not in cache:
            cache[key] = P.series(x, y, sign)
        return cache[key]

    offs = [(2 * beam * np.cos(a), 2 * beam * np.sin(a)) for a in np.arange(8) * np.pi / 4]
    for e in ev:
        e["vis_snr"] = spike(series(e["x"], e["y"]), e["k0"], e["k1"])
        e["ctrl"] = [spike(series(e["x"] + dx, e["y"] + dy), e["k0"], e["k1"]) for dx, dy in offs]
    res = {"uvmin_lambda": UVMIN, "phase_sign": sign, "beam_arcsec": beam, "summary": {}}
    for src in ("casa", "paircars", "sharma"):
        v = np.array([e["vis_snr"] for e in ev if e["src"] == src], float)
        c = np.array([x for e in ev if e["src"] == src for x in e["ctrl"]], float)
        res["summary"][src] = {
            "n": int(v.size), "n_testable": int(np.isfinite(v).sum()), "vis_snr_median": float(np.nanmedian(v)) if v.size else None,
            "frac_vis_snr_gt5": float(np.nanmean(v > 5)) if v.size else None,
            "frac_vis_snr_gt3": float(np.nanmean(v > 3)) if v.size else None,
            "controls_frac_gt5": float(np.nanmean(c > 5)) if c.size else None,
            "controls_frac_gt3": float(np.nanmean(c > 3)) if c.size else None,
        }
        print(src, res["summary"][src])
    res["events"] = [{k: v for k, v in e.items()} for e in ev]
    (OUT / f"vis_check{SFX}.json").write_text(json.dumps(res, indent=1) + "\n")
    figure(P, ev, top, series, res)
    return 0


def figure(P, ev, top, series, res):
    t = 0.5 * np.arange(P.nt)
    fig, ax = plt.subplots(2, 2, figsize=(13, 9))
    s = series(top["x"], top["y"])
    ax[0, 0].plot(t, s, lw=0.7, color="k", label=f"at the burst ({top['x']:.0f}″, {top['y']:.0f}″)")
    ctrl = series(top["x"] + 2 * res["beam_arcsec"], top["y"])
    ax[0, 0].plot(t, ctrl - np.nanmedian(ctrl) + np.nanmedian(s) - 0.4 * np.nanstd(s), lw=0.7, color="0.6",
                  label="control, two beams west (shifted down)")
    ax[0, 0].axvline(t[top["k0"]], color="r", lw=0.6)
    ax[0, 0].set_xlabel("time from 03:24:33.25 UT (s)")
    ax[0, 0].set_ylabel("phased visibility, Re (Jy)")
    ax[0, 0].legend(fontsize=8)
    ax[0, 0].set_title(f"a  Brightest burst of our CASA remake, straight from the visibilities\n"
                       f"(baselines > {UVMIN:.0f} λ; no imager, no subtraction)", fontsize=10)

    bins = np.arange(-6, 40, 1.0)
    for src, col, name in (("casa", "tab:red", "our CASA remake"), ("paircars", "tab:blue", "our P-AIRCARS run"),
                           ("sharma", "tab:green", "Sharma's residual maps")):
        v = np.clip([e["vis_snr"] for e in ev if e["src"] == src and np.isfinite(e["vis_snr"])], -6, 39)
        ax[0, 1].hist(v, bins=bins, histtype="step", color=col, lw=1.4, label=f"{name} ({len(v)})")
    c = np.clip([x for e in ev for x in e["ctrl"] if np.isfinite(x)], -6, 39)
    ax[0, 1].hist(c, bins=bins, histtype="stepfilled", color="0.85", weights=np.full(len(c), 1 / 8),
                  label="controls (two beams away; ÷8)")
    ax[0, 1].axvline(5, color="k", lw=0.6, ls=":")
    ax[0, 1].set_xlabel("spike in the visibilities at the burst (σ, local)")
    ax[0, 1].set_ylabel("bursts")
    ax[0, 1].legend(fontsize=8)
    ax[0, 1].set_title("b  Is there a spike at each detected burst?", fontsize=10)

    for src, col in (("casa", "tab:red"), ("paircars", "tab:blue"), ("sharma", "tab:green")):
        e2 = [e for e in ev if e["src"] == src]
        ax[1, 0].scatter([t[e["k0"]] for e in e2], [e["vis_snr"] for e in e2], s=12, color=col, alpha=0.7)
    ax[1, 0].axhline(5, color="k", lw=0.6, ls=":")
    ax[1, 0].set_xlabel("time from 03:24:33.25 UT (s)")
    ax[1, 0].set_ylabel("spike in the visibilities (σ)")
    ax[1, 0].set_title("c  Spike strength against time (colours as in b)", fontsize=10)

    for src, col in (("casa", "tab:red"), ("paircars", "tab:blue"), ("sharma", "tab:green")):
        e2 = [e for e in ev if e["src"] == src]
        ax[1, 1].scatter([e["snr"] for e in e2], [e["vis_snr"] for e in e2], s=12, color=col, alpha=0.7)
    ax[1, 1].set_xscale("log")
    ax[1, 1].set_xticks([5, 10, 20, 50])
    ax[1, 1].set_xticklabels(["5", "10", "20", "50"])
    ax[1, 1].axhline(5, color="k", lw=0.6, ls=":")
    ax[1, 1].set_xlabel("peak / σ_map in the images where it was detected")
    ax[1, 1].set_ylabel("spike in the visibilities (σ)")
    ax[1, 1].set_title("d  Image strength against visibility spike", fontsize=10)
    fig.suptitle("240 MHz, scan 1133148288, 3 December 2015: detected bursts checked in the visibilities", fontsize=12)
    fig.tight_layout()
    for e in ("png", "svg"):
        fig.savefig(OUT / f"vis_check{SFX}.{e}", dpi=110)


if __name__ == "__main__":
    raise SystemExit(main())
