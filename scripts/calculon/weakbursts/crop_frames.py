import sys, glob, numpy as np
from astropy.io import fits
d, out, half = sys.argv[1], sys.argv[2], int(sys.argv[3]); dx, dy = (int(sys.argv[4]), int(sys.argv[5])) if len(sys.argv) > 5 else (0, 0)
files = sorted(glob.glob(f"{d}/B_*.fits"))
ims, bmaj, bmin, bpa, idx = [], [], [], [], []
for f in files:
    h = fits.getheader(f); a = fits.getdata(f).squeeze()
    ny, nx = a.shape; cy, cx = int(h["CRPIX2"]) - 1 + dy, int(h["CRPIX1"]) - 1 + dx
    ims.append(a[cy-half:cy+half, cx-half:cx+half].astype(np.float32))
    bmaj.append(h.get("BMAJ", np.nan)); bmin.append(h.get("BMIN", np.nan)); bpa.append(h.get("BPA", np.nan))
    idx.append(int(f.split("_")[-1].split(".")[0]))
h0 = fits.getheader(files[0])
np.savez_compressed(out, cube=np.stack(ims), idx=np.array(idx), bmaj=np.array(bmaj), bmin=np.array(bmin), bpa=np.array(bpa),
    sun_shift_pix=(dx, dy), cdelt=abs(h0["CDELT1"])*3600, crval=(h0["CRVAL1"], h0["CRVAL2"]), dateobs=[fits.getheader(f)["DATE-OBS"] for f in files[:3]],
    bunit=h0.get("BUNIT"))
print(len(files), np.stack(ims).shape, h0.get("BUNIT"), h0["CDELT1"]*3600, h0["CRPIX1"], h0["DATE-OBS"])
