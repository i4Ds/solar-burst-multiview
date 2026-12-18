#!/usr/bin/env python3
"""Highlight figure: the step-by-step walkthrough of P-AIRCARS on 4 December 2015 (the deep dive).

Top: one number, the flux ratio 98.56 / 97.28 MHz, followed through the pipeline steps
     (walkthrough B9 table), with the Cen A hand flags cleared and kept.
Bottom: where following it back led, reusing the panels of dec4_highlight_lost_flags.py:
(a) raw Cen A spectrum, the four FM channels in red;
(b) tiles with a round-2 Cen A bandpass solution per fine channel of coarse channel 77, both runs;
(c) final 10 s image flux within 2 R_sun, beam-corrected, both runs.

    python scripts/dec4_highlight_deep_dive.py
Output: figures/quiet2015/dec4_highlight/dec4_deep_dive.{svg,png}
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
# walkthrough B9: ratio 98.56 / 97.28 MHz after each step
STAGES = ["Cen A\ncalibration\n(B3, B4)", "intensity\nself-calibration\n(B5, B6)",
          "polarisation\nround 0\n(B7)", "polarisation\nround 1\n(B7)", "final image\n(B8)"]
RATIO = {"original": [1.06, 0.99, 0.99, 1.26, 1.27], "fixed": [1.02, 1.01, 1.01, 1.01, 0.99]}
COL = {"original": "#ff7f0e", "fixed": "#2ca02c"}
OUT = REPO_ROOT / "figures/quiet2015/dec4_highlight"


def tiles_per_channel(run):
    w = glob.glob(f"{P}/work/{run}/20151204/*_target")[0]
    bc = f"{w}/calibrator_1133236576_ch_77_t_20151204035639_20151204035711_round_2.bcal"
    t = table(bc, ack=False)
    fl = t.getcol("FLAG")
    t.close()
    sw = table(f"{bc}/SPECTRAL_WINDOW", ack=False)
    fr = sw.getcol("CHAN_FREQ")[0] / 1e6
    sw.close()
    return fr, (~fl).any(axis=2).sum(axis=0)


fig = plt.figure(figsize=(16, 10))
gs = fig.add_gridspec(2, 3, height_ratios=[1, 1], width_ratios=[1.25, 1.25, 0.9], hspace=0.55)

# --- top: the number followed through the steps
t = fig.add_subplot(gs[0, :])
x = np.arange(len(STAGES))
for name, lab in (("original", "Cen A hand flags cleared before the flagging step"), ("fixed", "Cen A hand flags kept")):
    t.plot(x, RATIO[name], "o-", color=COL[name], lw=2.5, ms=9, label=lab)
    other = RATIO["fixed" if name == "original" else "original"]
    for xi, v, o in zip(x, RATIO[name], other):
        t.text(xi + 0.06, v + (0.012 if v >= o else -0.035), f"{v:.2f}", color=COL[name], fontsize=10)
t.axhline(1, color="0.5", lw=0.8, ls=":")
t.set_xticks(x); t.set_xticklabels(STAGES)
t.set_xlim(-0.4, len(STAGES) - 0.4); t.set_ylim(0.9, 1.36)
t.set_ylabel("brightness ratio\n98.56 MHz / 97.28 MHz")
t.legend(loc="upper left", fontsize=10)
t.annotate("the jump points to one step;\nwithin it, to two fine channels (98.80, 98.96 MHz, B7.2);\n"
           "their Cen A calibration (B3.5) used the FM radio channels,\nbecause the hand flags were cleared (B3.4)",
           xy=(3, 1.26), xytext=(0.55, 1.18), fontsize=10, va="center",
           arrowprops=dict(arrowstyle="->", color="0.3"))
t.set_title("Follow one number through every step: two frequencies 1.3 % apart should give the same quiet Sun",
            fontsize=12)

# --- bottom: where it led
z = np.load(REPO_ROOT / "data/quiet2015/dec4_walkthrough/dynspec_76-77.npz")
f = z["cena_f"]
m = np.nanmedian(z["cena_amp"], axis=0)
m = m / np.median(m)
inner = list(f[1:7]) + list(f[9:15])
a = fig.add_subplot(gs[1, 0])
cols = ["#d62728" if any(abs(v - r) < 0.01 for r in RFI) else ("#1f77b4" if any(abs(v - i) < 0.01 for i in inner) else "0.75")
        for v in f]
a.bar(f, m, width=0.13, color=cols)
a.set_yscale("log"); a.set_ylim(0.8, 60)
a.set_xlabel("frequency (MHz)"); a.set_ylabel("raw signal / typical channel")
a.set_title("(a) Cen A, the calibration source:\nFM radio in four fine channels (red)", fontsize=11)
a.text(0.02, 0.95, "we flag these four by hand\nbefore the pipeline runs\n(grey: edge channels, not used)",
       transform=a.transAxes, va="top", fontsize=10)

b = fig.add_subplot(gs[1, 1])
w = 0.06
for k, (name, lab) in enumerate((("original", "hand flags cleared"), ("fixed", "hand flags kept"))):
    fr, n = tiles_per_channel(RUNS[name])
    b.bar(fr + (k - 0.5) * w, n, w, color=COL[name], label=lab)
    for xv, v in zip(fr, n):
        if name == "original" and v > 0 and any(abs(xv - r) < 0.01 for r in RFI):
            b.text(xv - w / 2, v + 3, f"{v}", ha="center", fontsize=9)
for xv in RFI[1:]:
    b.axvspan(xv - 0.08, xv + 0.08, color="#d62728", alpha=0.08)
b.set_xticks(fr); b.set_xticklabels([f"{v + 1e-6:.2f}" for v in fr])
b.set_ylim(0, 190)
b.set_xlabel("fine channel of the 98.56 MHz band (MHz); red: FM radio")
b.set_ylabel("tiles with a calibration solution")
b.set_title("(b) With the hand flags cleared, two\nchannels are calibrated on the interference", fontsize=11)
b.legend(loc="upper left", fontsize=9)

c = fig.add_subplot(gs[1, 2])
xs = np.arange(2)
ww = 0.35
for k, (col, lab) in enumerate((("#1f77b4", "97.28 MHz"), ("#d62728", "98.56 MHz"))):
    vals = [FLUX[n][k] for n in ("original", "fixed")]
    bars = c.bar(xs + (k - 0.5) * ww, vals, ww, color=col, label=lab)
    for bb, v in zip(bars, vals):
        c.text(bb.get_x() + bb.get_width() / 2, v + 0.5, f"{v:.1f}", ha="center", fontsize=9)
for i, n in enumerate(("original", "fixed")):
    c.text(i, 41, f"ratio {FLUX[n][1] / FLUX[n][0]:.2f}", ha="center", weight="bold")
c.set_xticks(xs); c.set_xticklabels(["flags cleared", "flags kept"])
c.set_ylim(0, 45); c.set_ylabel("quiet Sun, total flux (kJy)")
c.legend(loc="lower center", fontsize=9)
c.set_title("(c) Final image:\nboth bands equal with the flags kept", fontsize=11)

fig.suptitle("A step-by-step walkthrough of the P-AIRCARS calibration (4 December 2015)", fontsize=14, y=0.97)
OUT.mkdir(parents=True, exist_ok=True)
fig.savefig(OUT / "dec4_deep_dive.svg", bbox_inches="tight")
fig.savefig(OUT / "dec4_deep_dive.png", dpi=100, bbox_inches="tight")
print(OUT / "dec4_deep_dive.png")
