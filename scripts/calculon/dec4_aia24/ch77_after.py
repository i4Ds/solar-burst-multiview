import numpy as np
from casacore.tables import table
O="/scratch/andre_csillaghy/paircars/out/1133236216_ch76-77_rfiflag/20151204"
def amp(p):
    t=table(p,ack=False); g=np.abs(t.getcol("CPARAM")); f=t.getcol("FLAG"); t.close(); g[f]=np.nan; return g
for kind,path in [("CenA bandpass","%s/calibrators/caltables/calibrator_1133236576_ch_%d.bcal"),("selfcal bandpass","%s/1133236216_target/caltables/selfcal_1133236216_ch_%d.bcal")]:
    for ch in (76,77):
        a=amp(path%(O,ch)); print(f"{kind:17s} ch{ch}: per-chan median {np.round(np.nanmedian(a,axis=(0,2)),3).tolist()}  flagged {np.isnan(a).mean()*100:.0f}%")
ms="/scratch/andre_csillaghy/paircars/data/1133236576_ch76-77_rfiflag/1133236576_ch76-77.ms"
t=table(ms,ack=False); fl=t.getcol("FLAG"); t.close(); print("CenA MS flags per channel %:", (fl.mean(axis=(0,2))*100).round(0).tolist())
