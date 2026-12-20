#!/usr/bin/env python3
"""Route B imaging: one CASA tclean image per 0.5 s integration of CORRECTED_DATA.

Settings from the HISTORY of the published 2022 FITS
(1133148288_187-188.0223.image.FITS, CASA 5.3 imager::clean):
1024², 50″, Stokes I, MFS over the band, SuperUniform, Hogbom, gain 0.1,
niter 8000, threshold 0. Phase centre = the MS's (16:32:43.56 −22:00:21, as in
the FITS). tclean stands in for classic clean (not in CASA 6).

Frame k is the k-th distinct TIME in the MS (centre ± 0.25 s).

    python casa_frames.py MS OUTDIR --start 0 --stop 592 [--niter 8000]

With --dt 1: frame k is the k-th whole UT second that holds data (as Rohit's
residual maps, labelled HH:MM:SS~HH:MM:SS+1). --weighting natural, --prefix F_
for the fixed-reference test (Rohit's tclean.last: natural, niter 20000).
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import numpy as np
from casatasks import exportfits, tclean
from casatools import table


def frame_times(ms: str) -> np.ndarray:
    tb = table()
    tb.open(ms)
    t = np.unique(np.round(tb.getcol("TIME"), 3))
    tb.close()
    return t


def casa_range(t_mjds: float, half: float = 0.25) -> str:
    from datetime import datetime, timedelta

    t0 = datetime(1858, 11, 17) + timedelta(seconds=float(t_mjds) - half)
    t1 = t0 + timedelta(seconds=2 * half)
    f = "%Y/%m/%d/%H:%M:%S.%f"
    return f"{t0.strftime(f)[:-3]}~{t1.strftime(f)[:-3]}"


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("ms")
    p.add_argument("outdir")
    p.add_argument("--start", type=int, default=0)
    p.add_argument("--stop", type=int, default=10**6)
    p.add_argument("--niter", type=int, default=8000)
    p.add_argument("--dt", type=float, default=0.5, choices=(0.5, 1.0))
    p.add_argument("--weighting", default="superuniform")
    p.add_argument("--prefix", default="B_")
    a = p.parse_args()
    out = Path(a.outdir)
    out.mkdir(parents=True, exist_ok=True)
    times = frame_times(a.ms)
    if a.dt == 1.0:
        secs = np.unique(np.floor(times))
        times = secs + 0.5  # centre of each whole second
    stop = min(a.stop, times.size)
    for k in range(a.start, stop):
        dest = out / f"{a.prefix}{k:04d}.fits"
        if dest.exists() and dest.stat().st_size > 1000:
            continue
        work = out / f"work_{a.start}"
        for suf in (".image", ".model", ".psf", ".residual", ".pb", ".sumwt", ".mask"):
            shutil.rmtree(str(work) + suf, ignore_errors=True)
        tr = casa_range(times[k], half=a.dt / 2)
        print(f"FRAME {k:04d} {tr}", flush=True)
        try:
            tclean(vis=a.ms, imagename=str(work), datacolumn="corrected", imsize=[1024, 1024],
                   cell="50arcsec", stokes="I", specmode="mfs", weighting=a.weighting, npixels=0,
                   deconvolver="hogbom", niter=a.niter, gain=0.1, threshold=0.0, pblimit=-1.0,
                   savemodel="none", timerange=tr, interactive=False, parallel=False)
            exportfits(imagename=str(work) + ".image", fitsimage=str(dest), overwrite=True)
            print(f"FRAME_OK {dest}", flush=True)
        except Exception as exc:  # noqa: BLE001 - keep going, log the frame
            print(f"FRAME_SKIP {k:04d} {exc}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
