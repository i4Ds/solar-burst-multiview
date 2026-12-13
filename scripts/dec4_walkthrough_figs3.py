#!/usr/bin/env python3
"""B2.4 and B2.5 illustrations (SVG) for docs/paircars-walkthrough-dec4.md: smearing, quack, reset of flags.
Same plotting code as the notebook (walkthrough/wt_figs.py), read here with python-casacore from the raw
Sun MS in P-AIRCARS-data/walkthrough/paircars (override with PAIRCARS_P)."""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams["svg.fonttype"] = "none"   # real text in the SVG: sharp when zoomed
from casacore.tables import table

from solarburst.config import REPO_ROOT

sys.path.insert(0, str(REPO_ROOT / "walkthrough"))
import wt_figs  # noqa: E402

P = os.environ.get("PAIRCARS_P", str(REPO_ROOT.parent / "P-AIRCARS-data/walkthrough/paircars"))
SUN_MS = f"{P}/data/1133236216_ch76-77/1133236216_ch76-77.ms"
FIG = REPO_ROOT / "figures/quiet2015/dec4_walkthrough"

for name, make in (("B2_4_smearing.svg", lambda: wt_figs.fig_smearing(SUN_MS, table)),
                   ("B2_4_smearing_sim.svg", lambda: wt_figs.fig_smearing_sim(SUN_MS, table)),
                   ("B2_4_quack.svg", lambda: wt_figs.fig_quack(SUN_MS, table)),
                   ("B2_5_reset.svg", lambda: wt_figs.fig_reset(SUN_MS, None, table))):
    fig = make()
    fig.savefig(FIG / name, dpi=150)
    plt.close(fig)
    print(FIG / name)
