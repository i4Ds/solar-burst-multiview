"""12 Jul 2014, pair 103-104: 10 s maps of the production run, the rerun as it is
(ref) and the rerun with the 132.075 MHz interference flagged (flag).

Per frame and channel: brightest point of Stokes I in MK (Rayleigh-Jeans from the
beam, as steps.rj_tb) and V/I there. Figure: brightest point against time for
131.84 and 133.12 MHz, and the 131.84 MHz maps of the frame where the production
run is brightest, in the three runs (jet, 0-1.6 MK, limb drawn).

    python jul12_rfi_compare.py <out_stem>
"""
from __future__ import annotations

import glob
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
from astropy.io import fits

OUT = "/scratch/andre_csillaghy/paircars/out"
SUB = "20140712/1089174016_target/imagedir_f_1.28_t_10.0_pol_IQUV_w_briggs_0.0_qs/final_hpcs"
RUNS = {"production (20 Dec)": "qs2_1089174016_ch103-104",
        "rerun, as it is": "jul12rfiref_1089174016_ch103-104",
        "rerun, 132.075 MHz flagged": "jul12rfiflag_1089174016_ch103-104"}
RSUN = 944.0   # arcsec, 12 Jul 2014


def tb_mk(jy, mhz, h):
    lam = 299792458.0 / (float(mhz) * 1e6)
    om = math.pi * math.radians(h["BMAJ"]) * math.radians(h["BMIN"]) / (4 * math.log(2))
    return jy * 1e-26 * lam ** 2 / (2 * 1.380649e-23 * om) / 1e6


def frames(tag, mhz):
    out = []
    for f in sorted(glob.glob(f"{OUT}/{tag}/{SUB}/*_freq_{mhz}_pol_IQUV_pbcor_HPC.fits")):
        h = fits.getheader(f); d = fits.getdata(f)[:, 0]
        i = tb_mk(d[0], mhz, h); v = tb_mk(d[3], mhz, h)
        k = np.unravel_index(np.nanargmax(i), i.shape)
        x_as = (k[1] + 1 - h["CRPIX1"]) * h["CDELT1"]; y_as = (k[0] + 1 - h["CRPIX2"]) * h["CDELT2"]
        t = re.search(r"time_(\d{14})", f).group(1)
        out.append({"time": f"{t[8:10]}:{t[10:12]}:{t[12:14]}", "peak_mk": float(i[k]),
                    "v_over_i": float(v[k] / i[k]), "x_as": round(float(x_as)), "y_as": round(float(y_as)), "file": f})
    return out


def main() -> int:
    stem = Path(sys.argv[1])
    res = {name: {m: frames(tag, m) for m in ("131.84", "133.12")} for name, tag in RUNS.items()}
    summ = {}
    for name, r in res.items():
        summ[name] = {}
        for m, fr in r.items():
            p = np.array([x["peak_mk"] for x in fr])
            summ[name][m] = ({"frames": len(p), "peak_min_mk": round(float(p.min()), 3),
                              "peak_max_mk": round(float(p.max()), 3), "max_over_min": round(float(p.max() / p.min()), 2),
                              "abs_v_over_i_max": round(float(max(abs(x["v_over_i"]) for x in fr)), 3)}
                             if len(p) else {"frames": 0})
    rfi = {}
    for arm in ("ref", "flag"):
        j = Path(f"/scratch/andre_csillaghy/qs-cmp/jul12rfi/{arm}/rfi.json")
        if j.exists():
            rfi[arm] = json.loads(j.read_text())
    stem.with_suffix(".json").write_text(json.dumps({"summary": summ, "rfi": rfi, "frames": res}, indent=1))
    print(json.dumps(summ, indent=1))

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["svg.fonttype"] = "none"
    fig = plt.figure(figsize=(14, 9.5), layout="constrained")
    gs = fig.add_gridspec(2, 3, height_ratios=[1, 1.25])
    cols = ["0.5", "tab:blue", "tab:red"]
    for j, m in enumerate(("131.84", "133.12")):
        ax = fig.add_subplot(gs[0, j])
        for c, (name, r) in zip(cols, res.items()):
            fr = r[m]
            if fr:
                ax.plot(range(len(fr)), [x["peak_mk"] for x in fr], "o-", color=c, ms=3, label=name)
        ax.set_yscale("log" if m == "131.84" else "linear"); ax.set_title(f"{m} MHz: brightest point per 10 s frame")
        ax.set_xlabel("frame (10 s each, from 04:20:09 UT)"); ax.set_ylabel("MK")
        ax.legend(fontsize=7)
    ax = fig.add_subplot(gs[0, 2]); ax.axis("off")
    lines = []
    for name, s in summ.items():
        a = s["131.84"]
        lines.append(f"{name}:\n  131.84 MHz max/min {a.get('max_over_min', '-')}, |V/I| up to {a.get('abs_v_over_i_max', '-')}")
    if "flag" in rfi:
        lines.append("flagged: " + ", ".join(f"{x['mhz']:.3f}" for x in rfi["flag"]["flagged"]) + " MHz")
    ax.text(0, 1, "\n".join(lines), va="top", fontsize=8.5, family="monospace")
    prod = res["production (20 Dec)"]["131.84"]
    if prod:
        kmax = int(np.argmax([x["peak_mk"] for x in prod]))
        for j, (name, r) in enumerate(res.items()):
            ax = fig.add_subplot(gs[1, j])
            fr = r["131.84"]
            if len(fr) <= kmax:
                ax.set_title(f"{name}: no map"); ax.axis("off"); continue
            f = fr[kmax]["file"]; h = fits.getheader(f)
            i = tb_mk(fits.getdata(f)[0, 0], 131.84, h)
            n = i.shape[0]; ext = (np.array([0.5 - h["CRPIX1"], n + 0.5 - h["CRPIX1"]]) * h["CDELT1"])
            im = ax.imshow(i, origin="lower", cmap="jet", vmin=0, vmax=1.6,
                           extent=[ext[0], ext[1], ext[0], ext[1]], rasterized=True)
            ax.add_patch(plt.Circle((0, 0), RSUN, fill=False, color="w", lw=0.8))
            ax.plot(fr[kmax]["x_as"], fr[kmax]["y_as"], "+", color="w", ms=12, mew=1.5)
            ax.set_xlim(-6000, 6000); ax.set_ylim(-6000, 6000)
            ax.set_title(f"{name}\n131.84 MHz, {fr[kmax]['time']} UT, peak {fr[kmax]['peak_mk']:.2f} MK", fontsize=9)
            ax.set_xlabel("x (arcsec)"); ax.set_ylabel("y (arcsec)")
        fig.colorbar(im, ax=fig.axes[-3:], label="T_B (MK)", shrink=0.8)
        fig.text(0.01, 0.005, "+ = brightest point of the frame; circle = solar limb", fontsize=8)
    fig.suptitle("12 Jul 2014, 131.84 / 133.12 MHz: P-AIRCARS with and without\nthe 132.075 MHz interference flagged")
    fig.savefig(stem.with_suffix(".svg"))
    print("COMPARE_DONE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
