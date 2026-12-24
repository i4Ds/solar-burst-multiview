"""Far-calibrator image before and after scaling it to the Oberoi et al. 2017 flux of its own data.

Rows: 108, 160, 217 MHz (first channel of each pair, 03:51:14 UT). Columns: standard run,
Hyd A 440 days away (P-AIRCARS calibrator step) as made, the same scaled so that its disc flux
equals the Oberoi flux on ~10 wavelength baselines (configs/quiet/calibrators_2013_oberoi_flux.csv).
One colour scale per row, set by the standard run.

    python scripts/qs2013/oberoi_rescale_figure.py data/quiet2013/fulltest/fits out.png [run]
"""
import sys

import matplotlib
import numpy as np
import pandas as pd

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from fulltest_figure import ROWS, TITLE, load  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

fitsdir, out = sys.argv[1:3]
run = sys.argv[3] if len(sys.argv) > 3 else "cal_d440"
r = pd.read_csv("configs/quiet/calibrators_2013_oberoi_flux.csv")
r = r[r.estimate == "ds_10wl"]
fig, ax = plt.subplots(3, 3, figsize=(9.5, 9.6), constrained_layout=True)
for i, (pair, band) in enumerate(ROWS):
    ref, ext = load(f"{fitsdir}/reference_{pair}.fits")
    im, ext2 = load(f"{fitsdir}/{run}_{pair}.fits")
    fq = min(r[(r.variant == run)].freq_mhz, key=lambda f: abs(f - {"84-85": 107.5, "125-126": 160.0, "169-170": 216.3}[pair]))
    k = 1 / r[(r.variant == run) & (r.freq_mhz == fq)].image_over_oberoi.iloc[0]
    kref = r[(r.variant == "reference") & (r.freq_mhz == fq)].image_over_oberoi.iloc[0]
    vmax = np.nanpercentile(ref, 99.9)
    cols = [(ref, ext, f"Standard run\n(disc flux = {kref:.2f} × Oberoi)"),
            (im, ext2, TITLE.get(run, run).split("\n")[0] + f"\nas made ({1 / k:.2f} × Oberoi)"),
            (im * k, ext2, TITLE.get(run, run).split("\n")[0] + f"\nscaled × {k:.2f} to the Oberoi flux")]
    for j, (a, e, t) in enumerate(cols):
        x = ax[i, j]
        m = x.imshow(a, origin="lower", extent=e, cmap="jet", vmin=0, vmax=vmax)
        for rr in (1, 2):
            x.add_patch(plt.Circle((0, 0), rr, fill=False, color="w", lw=.8, ls="-" if rr == 1 else "--"))
        x.text(.03, .04, f"peak {np.nanmax(a):.2f} MK", color="w", fontsize=9, transform=x.transAxes)
        x.set_title(t, fontsize=10)
        x.set_xticks([-2, 0, 2])
        x.set_yticks([-2, 0, 2])
        x.tick_params(labelsize=8)
        if j == 0:
            x.set_ylabel(f"{band} ({fq:.2f} MHz)\n(R$_\\odot$)", fontsize=11)
    fig.colorbar(m, ax=ax[i, :], shrink=.9, label="T$_B$ (MK)")
fig.suptitle("1 Dec 2015, 03:51:14 UT: a calibrator 440 days away, brightness fixed with the Oberoi et al. 2017 flux",
             fontsize=11)
fig.savefig(out, dpi=72)
