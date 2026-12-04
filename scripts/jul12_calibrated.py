#!/usr/bin/env python3
"""12 July 2014, 04:20-04:24 UT (1089174016): Mohan mean before and after calibration.

Rows: DATA column (no bandpass), 3C444 bandpass (-5.4 h), Vir A bandpass (+5.4 h).
Columns: 108 / 162 / 217 / 240 MHz. CASA SuperUniform, 24 x 10 s, Haslam 1982 at
this pointing, solar north up, each panel scaled to its own peak.

    python scripts/jul12_calibrated.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plot_quiet_casa_mean import BANDS, load_band, p_angle, show  # noqa: E402

D = Path("data/quiet2015/jul12")
OUT = Path("figures/quiet2015/jul12_calibrated.png")
ROWS = (
    ("mean_tb", "DATA column, no bandpass"),
    ("mean_tb_3C444", "3C444 bandpass (11 Jul 22:56 UT, −5.4 h)"),
    ("mean_tb_VirA", "Vir A bandpass (12 Jul 09:41 UT, +5.4 h)"),
)


def main() -> None:
    pang = p_angle("2014-07-12T04:22:00")
    fig, axes = plt.subplots(3, 4, figsize=(14.8, 11.4), constrained_layout=True)
    for r, (sub, label) in enumerate(ROWS):
        line = []
        for c, lab in enumerate(BANDS):
            rec = load_band(D / sub / f"{lab}MHz_tb.npz", pang)
            ax = axes[r, c]
            pk = show(ax, rec, f"{lab} MHz ({rec['n']} frames)", ylabel=(c == 0))
            if r < 2:
                ax.set_xlabel("")
            line.append(f"{pk:.2f}")
        axes[r, 0].annotate(label, xy=(-0.30, 0.5), xycoords="axes fraction", rotation=90,
                            va="center", ha="center", fontsize=11)
        print(f"{sub:14s} peaks MK {' / '.join(line)}")
    fig.suptitle("12 July 2014, 04:20–04:24 UT. CASA SuperUniform, mean of 24 × 10 s, "
                 "Haslam 1982 at this pointing, Mohan 5σ. Phase-only bandpass (GGSM model). "
                 "Each panel its own peak. Solar north up.", fontsize=11)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, dpi=140, bbox_inches="tight")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
