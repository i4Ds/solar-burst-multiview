#!/usr/bin/env python3
"""Dynamic range of the 4 December 2015 maps with P-AIRCARS's own calc_solar_image_stat.

DR = peak / RMS, RMS outside a 50 arcmin radius around the peak (P-AIRCARS default).
Needs full-field images, so it runs on the FITS behind each panel of
dec4_casa_vs_paircars.png, not on the 5000" crops:

  CASA      casa_su_model frames (582 x 0.5 s, Cen A sky-model bandpass, Jy/beam):
            the full-field mean of all frames (what the panel shows, before the Mohan
            scale, which DR does not depend on) and the median single-frame DR.
  P-AIRCARS one 280 s map per channel, images/ (no beam correction) and pbcor/.

    source ~/paircars/env.sh; python dr_paircars.py > dr_dec4.txt
"""
from __future__ import annotations

import glob
import os
import tempfile
from pathlib import Path

import numpy as np
from astropy.io import fits

from paircars.utils.image_utils import calc_solar_image_stat

Q = Path(f"/scratch/{os.environ['USER']}/mwa/quiet_noon/1133236216")
PC = Path(f"/scratch/{os.environ['USER']}/paircars/out")
BANDS = (("108", "84-85"), ("162", "125-126"), ("217", "169-170"), ("240", "187-188"))
IMG = "imagedir_f_1.28_t_280.0_pol_I_w_briggs_0.0_quiet"


def stat(path: str) -> tuple[float, float, float]:
    s = calc_solar_image_stat(path)
    return s[0], s[2], s[6]  # peak, rms, rms dynamic range


def casa(lab: str) -> None:
    frames = sorted(glob.glob(str(Q / "casa_su_model" / f"{lab}MHz_*.fits")))
    acc, hdr, drs = None, None, []
    for f in frames:
        d = np.squeeze(fits.getdata(f)).astype(np.float64)
        if not np.isfinite(d).any() or np.nanmax(d) <= 0:
            continue
        drs.append(stat(f)[2])
        acc = d if acc is None else acc + d
        hdr = hdr or fits.getheader(f)
    mean = acc / len(drs)
    with tempfile.NamedTemporaryFile(suffix=".fits", delete=False) as tmp:
        fits.writeto(tmp.name, mean.astype(np.float32), hdr, overwrite=True)
        pk, rms, dr = stat(tmp.name)
    os.unlink(tmp.name)
    print(f"CASA      {lab} MHz  mean of {len(drs)} frames: peak {pk:.3g} Jy/beam  rms {rms:.3g}  DR {dr:.0f}   "
          f"single 0.5 s frames: DR median {np.median(drs):.0f} (10-90 % {np.percentile(drs, 10):.0f}-"
          f"{np.percentile(drs, 90):.0f})", flush=True)


def paircars(lab: str, pair: str) -> None:
    base = PC / f"1133236216_ch{pair}" / "20151204" / "1133236216_target" / IMG
    for sub in ("images", "pbcor"):
        for f in sorted(glob.glob(str(base / sub / "*_pol_I*.fits"))):
            pk, rms, dr = stat(f)
            print(f"P-AIRCARS {lab} MHz  {sub:6s} {Path(f).name}: peak {pk:.3g}  rms {rms:.3g}  DR {dr:.0f}",
                  flush=True)


def main() -> int:
    for lab, pair in BANDS:
        paircars(lab, pair)
        casa(lab)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
