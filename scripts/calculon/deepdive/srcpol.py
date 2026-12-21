"""26 Mar 2015 deep dive, check 1: Stokes I/Q/U/V at the compact source and on the disk, per channel and 10 s frame.
Reads the pipeline's full-Stokes HPC maps; writes a TSV."""
import glob, re, sys
import numpy as np
from astropy.io import fits
obsid = sys.argv[1]; out = sys.argv[2]
rows = []
for d in sorted(glob.glob(f"/scratch/andre_csillaghy/paircars/out/qs2_{obsid}_ch*/*/{obsid}_target/imagedir_*_qs/final_hpcs")):
    for f in sorted(glob.glob(d + "/time_*_pol_IQUV_pbcor_HPC.fits")):
        m = re.search(r"time_(\d{14}\.\d)_freq_([\d.]+)_", f)
        h = fits.open(f)[0]; x = np.squeeze(h.data).astype(float); hd = h.header
        I, Q, U, V = x
        ny, nx = I.shape
        yy, xx = np.mgrid[:ny, :nx]
        X = (xx - (hd["CRPIX1"] - 1)) * hd["CDELT1"] * 3600 / (1 if abs(hd["CDELT1"]) > 0.5 else 1) if False else (xx - (hd["CRPIX1"] - 1)) * hd["CDELT1"] + hd["CRVAL1"]
        Y = (yy - (hd["CRPIX2"] - 1)) * hd["CDELT2"] + hd["CRVAL2"]
        # HPC header in arcsec?
        if hd.get("CUNIT1", "arcsec").strip() == "deg":
            X *= 3600; Y *= 3600
        r = np.hypot(X, Y)
        inner = r < 2 * 960
        k = np.nanargmax(np.where(inner, I, np.nan)); py, px = np.unravel_index(k, I.shape)
        disk = (r < 960) & (np.hypot(X - X[py, px], Y - Y[py, px]) > 400)
        rows.append((m.group(2), m.group(1), f"{X[py, px]:.0f}", f"{Y[py, px]:.0f}", f"{I[py, px]:.1f}",
                     f"{Q[py, px] / I[py, px]:.3f}", f"{U[py, px] / I[py, px]:.3f}", f"{V[py, px] / I[py, px]:.3f}",
                     f"{np.nanmedian(I[disk]):.1f}", f"{np.nanmedian(V[disk]) / np.nanmedian(I[disk]):.3f}",
                     f"{np.nanmax(np.abs(V[inner])) / I[py, px]:.3f}"))
with open(out, "w") as fh:
    fh.write("mhz\ttime\tx_peak\ty_peak\tI_peak\tQ/I\tU/I\tV/I\tI_disk_median\tV/I_disk_median\tmax|V|/I_peak\n")
    for r in rows: fh.write("\t".join(r) + "\n")
print(len(rows), "rows")
