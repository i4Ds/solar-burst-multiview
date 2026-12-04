#!/usr/bin/env python3
"""12 July 2014: 3C444 and Vir A imaged with their own phase-only bandpass (CASA self-check).

Briggs 0, 40" cells, phase centre on the catalogue position. Reports peak, peak / rms
(rms from a corner), and the offset of the peak from the phase centre.

    python scripts/jul12_cal_selfcheck.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from astropy.io import fits

D = Path("data/quiet2015/jul12/selfcheck")
OUT = Path("figures/quiet2015/jul12_cal_selfcheck.png")
W = 150  # half-width in pixels (100 arcmin at 40")

fig, ax = plt.subplots(2, 4, figsize=(14, 7.4), constrained_layout=True)
for r, t in enumerate(("3C444", "VirA")):
    for c, b in enumerate(("108", "162", "217", "240")):
        with fits.open(D / f"{b}MHz_casa_{t}.fits") as h:
            d = np.squeeze(h[0].data)
            cell = abs(h[0].header["CDELT1"]) * 3600
        n = d.shape[0]
        s = d[n // 2 - W:n // 2 + W, n // 2 - W:n // 2 + W]
        pk = float(np.nanmax(s))
        iy, ix = np.unravel_index(np.nanargmax(s), s.shape)
        rms = float(np.nanstd(d[:200, :200]))
        off = float(np.hypot(ix - W, iy - W) * cell)
        e = W * cell / 60
        ax[r, c].imshow(s, origin="lower", cmap="inferno", vmin=-0.05 * pk, vmax=pk,
                        extent=[e, -e, -e, e])
        ax[r, c].set_title(f'{t} {b} MHz: {pk:.0f} Jy/beam, {pk / rms:.0f}σ, peak {off:.0f}" off',
                           fontsize=9)
        print(f"{t:5s} {b} MHz  peak {pk:8.1f} Jy/beam  rms {rms:6.2f}  peak/rms {pk / rms:5.0f}  "
              f'offset {off:4.0f}"')
for a in ax[-1]:
    a.set_xlabel("RA offset (arcmin)")
for a in ax[:, 0]:
    a.set_ylabel("Dec offset (arcmin)")
fig.suptitle("12 July 2014 calibrators imaged with their own phase-only bandpass "
             '(CASA, Briggs 0, 40" cells, centred on the catalogue position)', fontsize=11)
OUT.parent.mkdir(parents=True, exist_ok=True)
fig.savefig(OUT, dpi=120)
print(f"wrote {OUT}")
