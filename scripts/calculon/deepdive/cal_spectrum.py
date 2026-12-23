"""Calibrator spectrum per 40 kHz channel (first coarse channel) over the median, and the flagged fraction. Usage: cal_spectrum.py <ms> ... (deep dive 12 Jul / 17 Sep 2014)."""
import sys, numpy as np
sys.path.insert(0, "/home2/andre_csillaghy/mwa/qs/bin")
from solarburst.qa.measure import ms_amplitude_spectrum
from casacore.tables import table
for ms in sys.argv[1:]:
    amp, f = ms_amplitude_spectrum(ms, (50.0, 1e9))
    with table(ms, ack=False) as t:
        n = t.nrows(); fl = t.getcol("FLAG", 0, n, n // 50 or 1)   # every 50th row
    ff = fl.mean(axis=(0, 2))
    a = np.asarray(amp, float)
    med = np.nanmedian(a)
    print("==", ms.split("/")[-1], "median amp", round(float(med), 3))
    print("  amp/median per fine ch, coarse 1:", np.round(a[:32] / med, 2).tolist())
    print("  flagged fraction, coarse 1:", np.round(ff[:32], 2).tolist())
