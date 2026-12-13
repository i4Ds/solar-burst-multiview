#!/usr/bin/env python3
"""Raw dynamic spectra of the Sun and Cen A, 4 Dec 2015, coarse channels 76-77
(from scripts/calculon/dec4_walkthrough/dynspec.py). For docs/paircars-walkthrough-dec4.md."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as _plt
_plt.rcParams["svg.fonttype"] = "none"   # real text in the SVG: sharp when zoomed
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np
from matplotlib.colors import LogNorm
from astropy.time import Time
from solarburst.config import REPO_ROOT

z = np.load(REPO_ROOT / "data/quiet2015/dec4_walkthrough/dynspec_76-77.npz")
fig, ax = plt.subplots(1, 2, figsize=(14, 5.2), constrained_layout=True, gridspec_kw={"width_ratios": [2.2, 1]})
for a, k, title in ((ax[0], "sun", "Sun, obsid 1133236216 (0.5 s steps)"),
                    (ax[1], "cena", "Cen A, obsid 1133236576 (4 s steps)")):
    t = Time(z[k + "_t"] / 86400, format="mjd").datetime; f = z[k + "_f"]; amp = np.ma.masked_invalid(z[k + "_amp"].T)
    df = f[1] - f[0]
    cm = plt.get_cmap("viridis").copy(); cm.set_bad("0.75")
    im = a.pcolormesh(t, f, amp, shading="nearest", rasterized=True, cmap=cm, norm=LogNorm(np.nanpercentile(amp.filled(np.nan), 2), np.nanmax(amp.filled(np.nan))))
    a.axhline(97.92, color="w", ls=":", lw=1)
    a.text(t[0], 97.28, " coarse channel 76\n 97.28 MHz", color="w", va="center", fontsize=9)
    a.text(t[0], 98.56, " coarse channel 77\n 98.56 MHz", color="w", va="center", fontsize=9)
    a.xaxis.set_major_locator(mdates.SecondLocator(bysecond=[0, 30])); a.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M:%S")); a.tick_params(axis="x", labelrotation=30); a.set_xlabel("time (UT, 4 Dec 2015)")
    a.set_ylabel("frequency (MHz), 16 fine channels of 160 kHz"); a.set_title(title)
    fig.colorbar(im, ax=a, label="raw amplitude (correlator units)")
for fc in (97.995, 98.155, 98.795, 98.955):
    ax[1].annotate("interference", xy=(1.0, fc), xycoords=("axes fraction", "data"), xytext=(4, 0), textcoords="offset points",
                   fontsize=8, va="center", color="tab:red")
fig.suptitle("4 December 2015, coarse channels 76-77, raw data before any calibration (median over all baselines, XX and YY)")
out = REPO_ROOT / "figures/quiet2015/dec4_walkthrough/dec4_dynspec_76-77.svg"; out.parent.mkdir(parents=True, exist_ok=True)
fig.savefig(out, dpi=150); print(out)
