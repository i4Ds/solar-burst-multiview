"""Deep dive: scan mean of the full-Stokes HPC maps (all 10 s frames) per channel of one run.
Writes <out>/<tag>_<MHz>_iquv.npz with I, Q, U, V (Jy/beam), x, y (arcsec)."""
import glob, re, sys
from pathlib import Path
import numpy as np
from astropy.io import fits
run_glob, tag, out = sys.argv[1], sys.argv[2], Path(sys.argv[3])
out.mkdir(parents=True, exist_ok=True)
by_f = {}
for f in sorted(glob.glob(run_glob)):
    mhz = re.search(r"_freq_([\d.]+)_", f).group(1)
    by_f.setdefault(mhz, []).append(f)
for mhz, fs in by_f.items():
    st = None
    for f in fs:
        h = fits.open(f)[0]; d = np.squeeze(h.data).astype(float)
        st = d if st is None else st + d
    st /= len(fs); hd = h.header
    n = st.shape[-1]
    x = (np.arange(n) - (hd["CRPIX1"] - 1)) * hd["CDELT1"] + hd["CRVAL1"]
    y = (np.arange(st.shape[-2]) - (hd["CRPIX2"] - 1)) * hd["CDELT2"] + hd["CRVAL2"]
    if hd.get("CUNIT1", "arcsec").strip() == "deg":
        x, y = x * 3600, y * 3600
    np.savez_compressed(out / f"{tag}_{mhz}_iquv.npz", I=st[0], Q=st[1], U=st[2], V=st[3], x=x, y=y, nframes=len(fs))
    print(tag, mhz, len(fs))
