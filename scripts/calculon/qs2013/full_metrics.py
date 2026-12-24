"""Compare the full-test P-AIRCARS images with the reference run (docs/qs-2013-calibrators.md).

    python full_metrics.py > full_metrics.csv

For every run qs2013_<variant>_ch<pair> and the reference qs2_1132976944_ch<pair>, and for
every final helioprojective image (Stokes I, 28 times x 2 frequencies), it writes one row:
peak within 2 R_sun of the Sun centre (Jy/beam and Rayleigh-Jeans T_B), flux within 2 R_sun
(Jy), rms beyond 4 R_sun, DR = peak / rms, distance of the peak from the centre (R_sun),
and the correlation of the 2 R_sun cut-out with the reference image of the same time and
frequency.
"""
import glob
import os
import sys

import numpy as np
from astropy.io import fits

OUT = f"/scratch/{os.environ['USER']}/paircars/out"
SUB = "20151201/1132976944_target/imagedir_f_1.28_t_10.0_pol_IQUV_w_briggs_0.0*/final_hpcs"  # no _qs suffix if the watcher gave up early
RUNS = [("reference", "qs2_1132976944_ch{}")] + [
    (v, f"qs2013_{v}_ch{{}}") for v in ("near", "d7", "d440", "none")] + [
    (f"cal_{v}", f"qs2013cal_{v}_ch{{}}") for v in ("near", "d7", "d440")]  # second form (calpath-test.sbatch)
PAIRS = ["84-85", "125-126", "169-170"]
K_B, C, JY = 1.380649e-23, 299792458.0, 1e-26


def stokes_i(path):
    h = fits.getheader(path)
    d = fits.getdata(path).astype(float)
    d = d.reshape(-1, d.shape[-2], d.shape[-1])[0]          # Stokes axis first: I
    return h, np.nan_to_num(d)


def geometry(h, shape):
    yy, xx = np.indices(shape)
    x = (xx + 1 - h["CRPIX1"]) * h["CDELT1"] + h["CRVAL1"]
    y = (yy + 1 - h["CRPIX2"]) * h["CDELT2"] + h["CRVAL2"]
    return np.hypot(x, y) / h["RSUN_OBS"]                    # distance from centre in R_sun


def cutout_corr(a, b, m):
    a, b = a[m] - a[m].mean(), b[m] - b[m].mean()
    return float((a * b).sum() / np.sqrt((a * a).sum() * (b * b).sum()))


print("variant,pair,image,freq_mhz,peak_jyb,peak_tb_k,flux_2rsun_jy,rms,dr,peak_off_rsun,corr_ref")
for pair in PAIRS:
    ref = {}
    for variant, pat in RUNS:
        d = f"{OUT}/{pat.format(pair)}/{SUB}"
        for f in sorted(glob.glob(f"{d}/*_pol_IQUV_pbcor_HPC.fits")):
            h, im = stokes_i(f)
            r = geometry(h, im.shape)
            on, far = r < 2, r > 4
            iy, ix = np.unravel_index(np.argmax(np.where(on, im, -np.inf)), im.shape)
            peak = im[iy, ix]
            beam_sr = np.pi * np.radians(h["BMAJ"]) * np.radians(h["BMIN"]) / (4 * np.log(2))
            beam_pix = beam_sr / np.radians(h["CDELT1"] / 3600) ** 2
            fr = h["CRVAL3"]
            tb = peak * JY * C ** 2 / (2 * K_B * fr ** 2 * beam_sr)
            rms = np.sqrt(np.mean(im[far] ** 2))
            name = os.path.basename(f)
            if variant == "reference":
                ref[name] = im
            corr = cutout_corr(im, ref[name], on) if name in ref and variant != "reference" else np.nan
            print(f"{variant},{pair},{name},{fr / 1e6:.2f},{peak:.4g},{tb:.4g},"
                  f"{im[on].sum() / beam_pix:.4g},{rms:.4g},{peak / rms:.1f},{r[iy, ix]:.2f},{corr:.3f}")
    sys.stdout.flush()
