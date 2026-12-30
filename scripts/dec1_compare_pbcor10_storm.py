"""Storm polarisation of 1 Dec 2015: V/I and U/I at the Stokes I peak, per frequency, for
another machine's 10 s maps, our Cen A run before the 25 Dec phase rerun, and after it.

usage: python scripts/dec1_compare_pbcor10_storm.py THEIRS OURS_BEFORE OURS_RERUN OUT_DIR
Above 160 MHz the I peak is the noise storm; below, it is the disk centre.
"""
import glob, re, sys
from datetime import datetime
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from astropy.io import fits

T, B, R, out = sys.argv[1:5]


def frac(d):
    r = {}
    for f in glob.glob(d + "/**/*_pbcor.fits", recursive=True):
        fr = float(re.search(r"freq_([\d.]+)_", f).group(1))
        a = np.squeeze(fits.open(f)[0].data)
        j = np.unravel_index(np.nanargmax(a[0]), a[0].shape)
        r.setdefault(fr, []).append((a[2][j] / a[0][j] * 100, a[3][j] / a[0][j] * 100))
    return {k: np.array(v) for k, v in sorted(r.items())}


sets = [(frac(T), "theirs", "C3", "o"), (frac(B), "ours before the 25 Dec rerun", "C7", "s"),
        (frac(R), "ours after the rerun (official)", "C0", "D")]
fig, ax = plt.subplots(1, 2, figsize=(13, 4.6), constrained_layout=True)
for k, nm in ((1, "Stokes V / I at the I peak (%)"), (0, "Stokes U / I at the I peak (%)")):
    a_ = ax[0 if k == 1 else 1]
    for d, lab, c, m in sets:
        F = np.array(list(d))
        med = np.array([np.median(d[f][:, k]) for f in F])
        lo = np.array([np.percentile(d[f][:, k], 16) for f in F])
        hi = np.array([np.percentile(d[f][:, k], 84) for f in F])
        a_.errorbar(F, med, yerr=[med - lo, hi - med], fmt=m + "-", color=c, ms=5, capsize=2, label=lab)
    a_.axhline(0, color="grey", lw=.8)
    a_.axvspan(155, 245, color="orange", alpha=.07)
    a_.set_xlabel("Frequency (MHz)")
    a_.set_title(nm, fontsize=10)
    a_.grid(alpha=.3)
    a_.legend(fontsize=8)
fig.suptitle("1 December 2015, median over the 10 s frames (bars: 16-84 %). Shaded: the I peak is the noise storm. "
             + datetime.now().strftime("made %Y-%m-%d"), fontsize=10)
for ext in ("png", "svg"):
    fig.savefig(f"{out}/storm_pol.{ext}", dpi=90)
