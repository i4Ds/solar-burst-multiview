"""Test: does the 98.56 MHz brightening go away when the two highest fine channels are flagged in the Sun?

Makes a copy of the Sun MS of 4 Dec 2015, pair 76-77, ready for top2flag_run.sh:
1. reset weights and flags exactly as P-AIRCARS does at its start (casatasks.reset_weights_and_flags,
   which also writes the .reset marker, so P-AIRCARS does not reset again);
2. flag the fine channels at 98.795 and 98.955 MHz, which carry interference in Cen A (walkthrough B3.5).
Run with srun -M calc-cpu -n 1 in paircars_up_env. Argument: the copied MS.
Uses casatools only: python-casacore and casatools in one process crash (12 Dec 2026).
"""
import sys
import numpy as np
from casatools import table
from paircars.utils.casatasks import reset_weights_and_flags

ms = sys.argv[1].rstrip("/")
reset_weights_and_flags(ms)
tb = table(); tb.open(ms + "/SPECTRAL_WINDOW"); fr = tb.getcol("CHAN_FREQ")[:, 0] / 1e6; tb.close()
bad = [i for i, f in enumerate(fr) if any(abs(f - b) < 0.01 for b in (98.795, 98.955))]
assert len(bad) == 2, (bad, fr.round(3))
tb.open(ms, nomodify=False)
n = tb.nrows()
for start in range(0, n, 500000):
    k = min(500000, n - start)
    fl = tb.getcol("FLAG", start, k)          # casatools order: (corr, chan, row)
    fl[:, bad, :] = True
    tb.putcol("FLAG", fl, start, k)
tb.flush()
share = np.zeros(len(fr))
for start in range(0, n, 500000):
    k = min(500000, n - start)
    share += tb.getcol("FLAG", start, k).mean(axis=0).sum(axis=1)
tb.close()
print("channels", bad, fr[bad].round(3), "flagged share per channel (%):", (100 * share / n).round(1).tolist())
print("PREP_OK")
