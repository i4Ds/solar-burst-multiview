#!/usr/bin/env python3
"""Build one residual cube per band from our remake of Sharma et al. 2022 (§4.1-4.2).

Input: the per-scan crops of scripts/calculon/sharma_remake (Jy/beam, sky
orientation, 240² around the ephemeris Sun), copied to data/sharma_remake/crops/.
Output: data/sharma_remake/Tb_20151203_<ch>_ours.npz with
  cube (nt, 200, 200) T_B in K, solar north up, Sun at the centre, 50″ pixels;
  times (ISO), bmaj/bmin/bpa (deg, median), rsun_arcsec, obsid per frame.
T_B: solarburst.maps.jybeam_to_tb with our beam and imaging.tb_scale (as for
Rohit's FITS). Solar north up: rotate by the P angle (sunpy) at each scan's middle.

    python scripts/sharma_remake_cubes.py [--bands 187-188 ...]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from astropy.time import Time
from scipy.ndimage import rotate, shift

from solarburst.config import load
from solarburst.maps import jybeam_to_tb

ROOT = Path(__file__).resolve().parents[1]
import os

BASE = Path(os.environ.get("SHARMA_REMAKE_DIR", ROOT / "data/sharma_remake"))
CROPS = BASE / "crops"
OUT = BASE
OBSIDS = (1133148288, 1133148592, 1133148888, 1133149488, 1133149792, 1133150088)
N = 200


def solar_north_up(img: np.ndarray, sun_xy, p_deg: float) -> np.ndarray:
    """Shift the Sun to the array centre, rotate by P, crop N²."""
    n = img.shape[0]
    c = (n - 1) / 2.0
    ok = np.isfinite(img).astype(float)
    a = shift(np.nan_to_num(img), (c - sun_xy[1], c - sun_xy[0]), order=1)
    m = shift(ok, (c - sun_xy[1], c - sun_xy[0]), order=0)
    a = rotate(a, p_deg, reshape=False, order=1)
    m = rotate(m, p_deg, reshape=False, order=0)
    a[m < 0.5] = np.nan
    o = (n - N) // 2
    return a[o : o + N, o : o + N].astype(np.float32)


def main() -> int:
    from sunpy.coordinates import sun

    p = argparse.ArgumentParser()
    p.add_argument("--bands", nargs="*")
    a = p.parse_args()
    cfg = load("sharma2022")
    scale = float(cfg["imaging"]["tb_scale"])
    bands = [b for b in cfg["bands"] if b["channels"] != "125-126"]
    for band in bands:
        ch = band["channels"]
        if a.bands and ch not in a.bands:
            continue
        cubes, times, obs, bm = [], [], [], []
        for o in OBSIDS:
            f = CROPS / f"{o}_{ch}.npz"
            if not f.exists():
                print(f"{ch}: missing {f.name}")
                continue
            z = dict(np.load(f))  # unpack once: NpzFile re-reads an array on every access
            t = Time(z["time"] / 86400.0, format="mjd", scale="utc")
            tmid = t[len(t) // 2]
            pa = float(sun.P(tmid).deg)
            good = np.isfinite(z["bmaj"]) & (z["bmaj"] > 1e-6)
            bmaj, bmin = float(np.median(z["bmaj"][good])), float(np.median(z["bmin"][good]))
            freq = float(z["freq"])
            for k in range(len(z["cube"])):
                img = z["cube"][k]
                if not good[k] or not np.isfinite(img).any() or np.nanmax(np.abs(img)) == 0:
                    cubes.append(np.full((N, N), np.nan, np.float32))
                else:
                    tb = jybeam_to_tb(img, freq, bmaj, bmin, scale=scale)
                    cubes.append(solar_north_up(tb, z["sun_xy"], pa))
                times.append(t[k].isot)
                obs.append(o)
            bm.append((bmaj, bmin, float(np.median(z["bpa"][good]))))
            print(f"{ch} {o}: {len(z['cube'])} frames, P {pa:.2f}°, beam {bmaj*60:.2f}'x{bmin*60:.2f}'")
        if not cubes:
            continue
        bm = np.median(np.array(bm), axis=0)
        rsun = float(sun.angular_radius(Time(times[len(times) // 2])).arcsec)
        out = OUT / f"Tb_20151203_{ch}_ours.npz"
        np.savez_compressed(out, cube=np.stack(cubes), times=np.array(times), obsid=np.array(obs),
                            bmaj_deg=bm[0], bmin_deg=bm[1], bpa_deg=bm[2], rsun_arcsec=rsun, cell_arcsec=50.0)
        print("wrote", out, len(cubes))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
