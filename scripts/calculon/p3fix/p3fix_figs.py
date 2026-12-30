"""Step 7 of docs/p3test-walkthrough.md: P-AIRCARS on 7 Oct 2025, original vs control vs byname.

LOCAL/<variant>/ch<ch>.fits: first 10 s P-AIRCARS frame (pbcor, IQUV) of each run,
variants: orig (qs2_, 26 Dec), control (p3c2_), byname (p3b2_); reference column:
the calibrator-only WSClean image matched by tile name from the p3test run
(P3LOCAL/1443844816_ch<ch>/img/byname-image.fits).
Usage: python p3fix_figs.py LOCAL P3LOCAL OUTDIR
"""
import json
import os
import sys
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from astropy.coordinates import SkyCoord

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "p3test"))
sys.argv, _argv = ["x", "", ""], sys.argv
import p3test_figs as F  # noqa: E402
sys.argv = _argv

LOCAL, P3, OUT = sys.argv[1:4]
OBS = "1443844816"
CHS = ["69", "120", "177"]   # 268.72 MHz runs cancelled (budget; channel bad on both days)
COLS = [("ref", "calibrator only, matched by tile name\n(WSClean, step 5)"),
        ("orig", "P-AIRCARS original run\n(26 Dec 2026)"),
        ("control", "P-AIRCARS rerun, unchanged\n(control)"),
        ("byname", "P-AIRCARS rerun, calibrator\nmatched by tile name")]
MADE = f"made {datetime.now():%Y-%m-%d %H:%M}"


def path(v, ch):
    if v == "ref":
        return f"{P3}/{OBS}_ch{ch}/img/byname-image.fits"
    return f"{LOCAL}/{v}/ch{ch}.fits"


def main():
    fig, ax = plt.subplots(len(CHS), len(COLS), figsize=(4.0 * len(COLS), 3.7 * len(CHS)))
    rows = []
    for r, ch in enumerate(CHS):
        inf = json.load(open(f"{P3}/{OBS}_ch{ch}/info.json"))
        sun = SkyCoord(inf["sun"].split()[0], inf["sun"].split()[1])
        for c, (v, title) in enumerate(COLS):
            a = ax[r, c]
            p = path(v, ch)
            if not os.path.exists(p):
                a.text(.5, .5, "no map (run failed)", ha="center", transform=a.transAxes)
                a.set_xticks([]); a.set_yticks([])
                if r == 0:
                    a.set_title(title, fontsize=9)
                continue
            img, hd, ext, cdelt = F.load_img(p, sun)
            tb = F.tb_mk(img, hd, inf["mhz"])
            tot, comp, _ = F.measures(img, hd, ext, cdelt, inf["mhz"])
            vi = np.nan
            if v != "ref":
                from astropy.io import fits as _f
                cube = np.squeeze(_f.getdata(p)).astype(float)
                if cube.ndim == 3 and cube.shape[0] == 4:
                    iy, ix = np.unravel_index(np.nanargmax(cube[0]), cube[0].shape)
                    vi = float(cube[3, iy, ix] / cube[0, iy, ix])
            rows.append(dict(ch=ch, mhz=inf["mhz"], variant=v, peak_mk=float(np.nanmax(tb)),
                             flux_ratio=float(tot / F.disk_flux_jy(inf["mhz"])), in3=float(comp), v_over_i=vi))
            a.imshow(tb, origin="lower", extent=ext, cmap="jet", vmin=0, vmax=np.nanpercentile(tb, 99.9))
            a.text(0.03, 0.95, f"peak {np.nanmax(tb):.1f} MK\nflux {tot / F.disk_flux_jy(inf['mhz']):.2f} × 1 MK disk\n"
                   f"in 3′: {comp:.0%}" + (f"\nV/I at peak {vi:+.2f}" if np.isfinite(vi) else ""), transform=a.transAxes, va="top", fontsize=7.5, color="w",
                   bbox=dict(fc="0.3", alpha=.6, lw=0))
            for rr in (960, 1920):
                a.add_patch(plt.Circle((0, 0), rr, fill=False, color="w", lw=.7))
            a.set_xlim(2500, -2500); a.set_ylim(-2500, 2500)
            a.tick_params(labelsize=6)
            if r == 0:
                a.set_title(title, fontsize=9)
            if c == 0:
                a.set_ylabel(f"{inf['mhz']:.2f} MHz\nΔDec (″)", fontsize=8)
    fig.suptitle(f"Step 7. 7 Oct 2025, first 10 s frame (04:00:03 UT), Stokes I; only change between the last two "
                 f"columns: calibrator tables matched by tile name; {MADE}", fontsize=10)
    fig.tight_layout()
    fig.savefig(f"{OUT}/s7_paircars_byname.png", dpi=100)
    json.dump(rows, open(f"{OUT}/s7_tracked.json", "w"), indent=1)
    for x in rows:
        print(x)


main()
