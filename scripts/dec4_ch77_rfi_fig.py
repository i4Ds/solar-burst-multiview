#!/usr/bin/env python3
"""Plot scripts/calculon/dec4_aia24/ch77_caltab.log: raw visibility amplitude per 160 kHz channel
of the Sun and Cen A scans over coarse channels 76-77, and the P-AIRCARS bandpass amplitudes."""
import re
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from solarburst.config import REPO_ROOT

log = (REPO_ROOT / "scripts/calculon/dec4_aia24/ch77_caltab.log").read_text().splitlines()
spec, cur = {}, None
for l in log:
    if l.startswith(("Sun raw", "CenA raw")):
        cur = l.split()[0]; spec[cur] = []
    elif cur and "MHz" in l:
        f, a = l.split()[0], l.split()[2]; spec[cur].append((float(f), float(a)))
bp = {}
for l in log:
    m = re.match(r"(CenA bandpass|selfcal bandpass)\s+ch(\d+):.*per-chan median (\[.*\])", l)
    if m:
        bp[(m.group(1), int(m.group(2)))] = eval(m.group(3))
fig, ax = plt.subplots(1, 3, figsize=(17, 4.6), constrained_layout=True)
for a, k, c in ((ax[0], "CenA", "tab:purple"), (ax[1], "Sun", "tab:orange")):
    f, y = np.array(spec[k]).T
    a.bar(f, y, width=0.14, color=c)
    a.axvline(97.915, color="k", ls=":"); a.set_xlabel("frequency (MHz)"); a.set_ylabel("median |V| (raw, cross-correlations)")
    a.text(97.3, a.get_ylim()[1] * 0.9, "coarse ch 76\n97.28 MHz", ha="center"); a.text(98.55, a.get_ylim()[1] * 0.9, "coarse ch 77\n98.56 MHz", ha="center")
ax[0].set_title("Cen A scan 03:56 UT: interference in coarse channel 77")
ax[1].set_title("Sun scan 03:50 UT: no such spikes")
for ch, mk in ((76, "o"), (77, "s")):
    for kind, c in (("CenA bandpass", "tab:purple"), ("selfcal bandpass", "tab:orange")):
        y = bp[(kind, ch)]; ax[2].plot(np.arange(len(y)), y, mk + ("-" if ch == 77 else "--"), color=c, label=f"{kind}, ch {ch}")
ax[2].set_xlabel("bandpass channel within the coarse channel"); ax[2].set_ylabel("median gain amplitude")
ax[2].set_title("P-AIRCARS bandpass amplitudes"); ax[2].legend(fontsize=8)
fig.suptitle("4 December 2015, coarse channels 76-77: the Cen A calibrator scan has radio interference near 98.0-98.2 and 98.8-99.0 MHz")
out = REPO_ROOT / "figures/quiet2015/dec4_aia24/dec4_ch77_rfi.png"; fig.savefig(out, dpi=90); print(out)
