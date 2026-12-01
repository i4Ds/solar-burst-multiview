#!/usr/bin/env python3
"""Mean Mohan T_B for one quiet-noon band of 0.5 s CASA FITS.

    python quiet_noon_mean_tb.py FITS_GLOB OUT.npz --s-odot-jy S
"""
from __future__ import annotations

import argparse
import glob
import sys
from pathlib import Path

import numpy as np

_HERE = Path(__file__).resolve().parent
for root in (_HERE, _HERE.parents[1] / "src"):
    if (root / "solarburst" / "mohan2017.py").exists():
        sys.path.insert(0, str(root))
        break

from solarburst.maps import (  # noqa: E402
    crop_around_sun,
    frequency_hz,
    header_cell_arcsec,
    hpc_extent,
    load_casa_2d,
)
from solarburst.mohan2017 import scale_image  # noqa: E402
from solarburst.sharma2020 import NPIX, NSIG, _crop_header  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("pattern")
    p.add_argument("out")
    p.add_argument("--s-odot-jy", type=float, required=True)
    args = p.parse_args()
    paths = [Path(x) for x in sorted(glob.glob(args.pattern))]
    if not paths:
        print(f"no files for {args.pattern}", file=sys.stderr)
        return 1
    data0 = hdr0 = None
    origin = sun = None
    for path in paths:
        data, hdr = load_casa_2d(path)
        if float(np.nanmax(np.abs(data))) > 0:
            data0, hdr0 = data, hdr
            _, origin, sun = crop_around_sun(data, hdr, NPIX)
            break
    if data0 is None:
        print("no live frame", file=sys.stderr)
        return 1
    y0, x0 = origin[1], origin[0]
    extent = hpc_extent(
        NPIX, NPIX, cell_arcsec=header_cell_arcsec(hdr0), sun_xy=sun, origin=origin
    )
    acc = np.zeros((NPIX, NPIX), dtype=np.float64)
    f_nu: list[float] = []
    beams: list[tuple[float, float, float]] = []
    n_used = 0
    for i, path in enumerate(paths):
        data, hdr = load_casa_2d(path)
        crop = data[y0 : y0 + NPIX, x0 : x0 + NPIX]
        if crop.shape != (NPIX, NPIX) or float(np.nanmax(np.abs(crop))) == 0.0:
            continue
        try:
            rec = scale_image(
                crop, _crop_header(hdr, NPIX), args.s_odot_jy, nsig=NSIG, freq_hz=frequency_hz(hdr)
            )
        except ValueError:
            continue
        acc += rec["tb_K"]
        f_nu.append(float(rec["f_nu"]))
        beams.append((float(hdr["BMAJ"]), float(hdr["BMIN"]), float(hdr.get("BPA", 0.0))))
        n_used += 1
        if n_used % 50 == 0 or i + 1 == len(paths):
            print(f"  {path.name}  {n_used}/{len(paths)}  F={f_nu[-1]:.2f}", flush=True)
    if n_used == 0:
        print("no frame passed Mohan 5σ", file=sys.stderr)
        return 1
    mean = acc / n_used
    bmaj, bmin, bpa = np.median(np.asarray(beams), axis=0)
    f = np.asarray(f_nu, dtype=np.float64)
    np.savez_compressed(
        args.out,
        tb=mean.astype(np.float32),
        extent=np.asarray(extent, dtype=np.float64),
        bmaj_deg=np.float64(bmaj),
        bmin_deg=np.float64(bmin),
        bpa_deg=np.float64(bpa),
        n=np.int32(n_used),
        freq_hz=np.float64(frequency_hz(hdr0)),
        f_nu_mean=np.float64(np.mean(f)),
        f_nu_std=np.float64(np.std(f)),
        s_odot_jy=np.float64(args.s_odot_jy),
    )
    print(f"wrote {args.out} n={n_used} peak={float(np.nanmax(mean)):.4g} K")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
