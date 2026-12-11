"""Copy of the Cen A 1133236576 coarse-channel 76-77 MS with the interference channels flagged
(97.995, 98.155, 98.795, 98.955 MHz; see ch77_caltab.log). A .reset marker keeps P-AIRCARS
from unflagging it (run without --do_forcereset_weightflag)."""
import numpy as np, os
from casacore.tables import table
ms = "/scratch/andre_csillaghy/paircars/data/1133236576_ch76-77_rfiflag/1133236576_ch76-77.ms"
sw = table(ms + "/SPECTRAL_WINDOW", ack=False); fr = sw.getcol("CHAN_FREQ")[0] / 1e6; sw.close()
bad = [i for i, f in enumerate(fr) if any(abs(f - b) < 0.01 for b in (97.995, 98.155, 98.795, 98.955))]
print("channels", bad, fr[bad].round(3))
t = table(ms, readonly=False, ack=False)
fl = t.getcol("FLAG"); before = fl.mean()
fl[:, bad, :] = True; t.putcol("FLAG", fl); t.flush(); t.close()
t = table(ms, ack=False); fl = t.getcol("FLAG"); t.close()
print(f"flagged fraction {before*100:.1f}% -> {fl.mean()*100:.1f}%; per channel:", (fl.mean(axis=(0, 2)) * 100).round(0).tolist())
open(ms + "/.reset", "w").close()
print("FLAG_OK")
