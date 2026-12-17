#!/usr/bin/env python3
"""Highlight figure: why 98.56 MHz came out 27 % too bright on 4 December 2015 (P-AIRCARS lost our Cen A flags).

(a) raw Cen A spectrum (data/quiet2015/dec4_walkthrough/dynspec_76-77.npz), the four FM channels in red;
(b) tiles with a round-2 Cen A bandpass solution per fine channel of coarse channel 77, original and fixed run
    (work/<run>/20151204/*_target/calibrator_*_round_2.bcal under P-AIRCARS-data/walkthrough/paircars);
(c) final 10 s image flux within 2 R_sun, beam-corrected (final_hpcs FITS of both runs, B9 of the walkthrough).

    python scripts/dec4_highlight_lost_flags.py
Output: figures/quiet2015/dec4_highlight/dec4_lost_flags.{svg,png}
"""
import glob
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from casacore.tables import table

from solarburst.config import REPO_ROOT

plt.rcParams.update({"svg.fonttype": "none", "font.size": 11})
P = os.environ.get("PAIRCARS_P", str(REPO_ROOT.parent / "P-AIRCARS-data/walkthrough/paircars"))
RUNS = {"original": "1133236216_ch76-77_keep", "fixed": "1133236216_ch76-77_cenaflag"}
FLUX = {"original": (28.14, 35.63), "fixed": (28.07, 27.78)}   # kJy, 97.28 / 98.56 MHz (walkthrough B9)
RFI = (97.995, 98.155, 98.795, 98.955)
OUT = REPO_ROOT / "figures/quiet2015/dec4_highlight"


def tiles_per_channel(run):
    w = glob.glob(f"{P}/work/{run}/20151204/*_target")[0]
    t = table(f"{w}/calibrator_1133236576_ch_77_t_20151204035639_20151204035711_round_2.bcal", ack=False)
    fl = t.getcol("FLAG")
    t.close()
    sw = table(f"{w}/calibrator_1133236576_ch_77_t_20151204035639_20151204035711_round_2.bcal/SPECTRAL_WINDOW", ack=False)
    fr = sw.getcol("CHAN_FREQ")[0] / 1e6
    sw.close()
    return fr, (~fl).any(axis=2).sum(axis=0)


z = np.load(REPO_ROOT / "data/quiet2015/dec4_walkthrough/dynspec_76-77.npz")
f = z["cena_f"]
m = np.nanmedian(z["cena_amp"], axis=0)
m = m / np.median(m)
inner = list(f[1:7]) + list(f[9:15])
fig, ax = plt.subplots(1, 3, figsize=(16, 4.8), gridspec_kw=dict(width_ratios=[1.25, 1.25, 0.9]))

a = ax[0]
cols = ["#d62728" if any(abs(x - r) < 0.01 for r in RFI) else ("#1f77b4" if any(abs(x - i) < 0.01 for i in inner) else "0.75")
        for x in f]
a.bar(f, m, width=0.13, color=cols)
a.set_yscale("log"); a.set_ylim(0.8, 20)
a.set_xlabel("frequency (MHz)"); a.set_ylabel("raw signal / typical channel")
a.set_title("(a) Cen A, the calibration source:\nFM radio in four fine channels (red)", fontsize=11)
a.text(0.02, 0.95, "we flag these four by hand\nbefore the pipeline runs\n(grey: edge channels, not used)",
       transform=a.transAxes, va="top", fontsize=10)

b = ax[1]
w = 0.06
for k, (name, col, lab) in enumerate((("original", "#ff7f0e", "P-AIRCARS as released: our flags removed"),
                                      ("fixed", "#2ca02c", "fixed: our flags kept"))):
    fr, n = tiles_per_channel(RUNS[name])
    b.bar(fr + (k - 0.5) * w, n, w, color=col, label=lab)
    for x, v in zip(fr, n):
        if name == "original" and v > 0 and any(abs(x - r) < 0.01 for r in RFI):
            b.text(x - w / 2, v + 3, f"{v}", ha="center", fontsize=9)
for x in RFI[1:]:
    b.axvspan(x - 0.08, x + 0.08, color="#d62728", alpha=0.08)
b.set_xticks(fr); b.set_xticklabels([f"{x + 1e-6:.2f}" for x in fr])
b.set_ylim(0, 190)
b.set_xlabel("fine channel of the 98.56 MHz band (MHz); red: FM radio")
b.set_ylabel("tiles with a calibration solution")
b.set_title("(b) With our flags removed, two channels are\ncalibrated on the interference", fontsize=11)
b.legend(loc="upper left", fontsize=9)

c = ax[2]
xs = np.arange(2)
ww = 0.35
for k, (col, lab) in enumerate((("#1f77b4", "97.28 MHz"), ("#d62728", "98.56 MHz"))):
    vals = [FLUX[n][k] for n in ("original", "fixed")]
    bars = c.bar(xs + (k - 0.5) * ww, vals, ww, color=col, label=lab)
    for bb, v in zip(bars, vals):
        c.text(bb.get_x() + bb.get_width() / 2, v + 0.5, f"{v:.1f}", ha="center", fontsize=9)
for i, n in enumerate(("original", "fixed")):
    c.text(i, 41, f"ratio {FLUX[n][1] / FLUX[n][0]:.2f}", ha="center", weight="bold")
c.set_xticks(xs); c.set_xticklabels(["as released", "fixed"])
c.set_ylim(0, 45); c.set_ylabel("quiet Sun, total flux (kJy)")
c.legend(loc="lower center", fontsize=9)
c.set_title("(c) The Sun's final image:\nboth bands equal again", fontsize=11)

fig.suptitle("4 December 2015: why the 98.56 MHz band came out 27 % too bright", fontsize=13, y=1.02)
fig.tight_layout()
OUT.mkdir(parents=True, exist_ok=True)
fig.savefig(OUT / "dec4_lost_flags.svg", bbox_inches="tight")
fig.savefig(OUT / "dec4_lost_flags.png", dpi=110, bbox_inches="tight")
print(OUT / "dec4_lost_flags.png")
