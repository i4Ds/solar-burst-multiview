#!/usr/bin/env python3
"""B3.7: an image of Cen A from the calibrated calibrator data (a check, not a pipeline step).

Copies the two Cen A MSs the pipeline kept (calibrator_1133236576_ch_7{6,7}_..ms, 3 x 12 s, 6 fine channels,
Cen A tables applied in CORRECTED_DATA, GLEAM-X model in MODEL_DATA) to a scratch dir, images the data on all baselines and on the model's 36–973 λ, and the model,
with wsclean (Stokes I, Briggs 0, multiscale, 1600 x 1600 x 1', no primary-beam correction), and plots
figures/quiet2015/dec4_walkthrough/B3_7_cena_image.svg. Set CENA_WORK to choose the scratch dir."""
import glob
import os
import shutil
import subprocess

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from solarburst.config import REPO_ROOT
import sys
sys.path.insert(0, str(REPO_ROOT / "walkthrough"))
import wt_figs  # noqa: E402

plt.rcParams["svg.fonttype"] = "none"
P = os.environ.get("PAIRCARS_P", str(REPO_ROOT.parent / "P-AIRCARS-data/walkthrough/paircars"))
# Pipeline run the figures are made from (WT_RUN): the fixed P-AIRCARS run that keeps the Cen A flags.
# The original run with the flags lost is 1133236216_ch76-77_keep.
RUN = os.environ.get("WT_RUN", "1133236216_ch76-77_cenaflag")
K = glob.glob(f"{P}/work/{RUN}/20151204/*_target")[0]
W = os.environ.get("CENA_WORK", "/tmp/cena_image")
FIG = REPO_ROOT / "figures/quiet2015/dec4_walkthrough"
MHZ = {76: 97.28, 77: 98.56}
WSCLEAN = ["wsclean", "-size", "1600", "1600", "-scale", "1amin", "-weight", "briggs", "0", "-pol", "I",
           "-niter", "30000", "-mgain", "0.8", "-auto-threshold", "3", "-auto-mask", "6", "-multiscale",
           "-no-update-model-required", "-j", "8"]

os.makedirs(W, exist_ok=True)
UVCUT = ["-minuv-l", "36.3", "-maxuv-l", "972.8"]       # the baselines the Cen A model is valid for (B3.2)
for c in (76, 77):
    ms = f"{W}/cena_{c}.ms"
    if not os.path.exists(ms):
        shutil.copytree(glob.glob(f"{K}/calibrator_1133236576_ch_{c}_t_*.ms")[0], ms)
    for col, tag, extra in (("CORRECTED_DATA", "CORRECTED", []), ("CORRECTED_DATA", "CORRUV", UVCUT),
                            ("MODEL_DATA", "MODEL", UVCUT)):
        name = f"{W}/cena_{c}_{tag}"
        if not os.path.exists(f"{name}-image.fits"):
            subprocess.run(WSCLEAN + extra + ["-name", name, "-data-column", col, ms], check=True,
                           stdout=subprocess.DEVNULL)


fig, rows = wt_figs.fig_cena({c: f"{W}/cena_{c}" for c in (76, 77)}, MHZ)
fig.savefig(FIG / "B3_7_cena_image.svg", dpi=150)
if os.environ.get("CENA_PNG"):
    fig.savefig(os.environ["CENA_PNG"], dpi=60)
for c, pd, pu, pm, fd, fu, fm, rms in rows:
    print(f"ch{c}: peak all {pd:.0f}, 36-973 {pu:.0f}, model {pm:.0f} Jy/beam; within 5 deg: all {fd:.0f}, "
          f"36-973 {fu:.0f}, model {fm:.0f} Jy (36-973/model {fu / fm:.3f}); residual rms {rms:.2f} Jy/beam")
