#!/usr/bin/env python3
"""Briggs 0 Stokes I of a calibrator MS, phased to a given J2000 centre.

    python cal_phased.py MS OUT_PREFIX --phasecenter 'J2000 13h25m27.62s -43d01m08.80s'
"""
from __future__ import annotations

import argparse

from casatasks import exportfits, tclean

NGC5128 = "J2000 13h25m27.62s -43d01m08.80s"


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("ms")
    p.add_argument("out_prefix")
    p.add_argument("--phasecenter", default=NGC5128)
    args = p.parse_args()
    print(f"phasecenter={args.phasecenter}  ms={args.ms}", flush=True)
    tclean(
        vis=args.ms,
        imagename=args.out_prefix,
        datacolumn="data",
        imsize=[1536, 1536],
        cell="40arcsec",
        phasecenter=args.phasecenter,
        stokes="I",
        specmode="mfs",
        weighting="briggs",
        robust=0.0,
        deconvolver="hogbom",
        niter=3000,
        gain=0.1,
        threshold=0.0,
        pblimit=-1.0,
        savemodel="none",
        restoration=True,
        parallel=False,
        nterms=1,
        interactive=False,
    )
    exportfits(
        imagename=args.out_prefix + ".image",
        fitsimage=args.out_prefix + ".fits",
        overwrite=True,
    )
    print(f"CAL_PHASED_OK {args.out_prefix}.fits", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
