"""4 Dec 2015, pair 76-77: gain amplitudes of P-AIRCARS caltables and raw visibility amplitude per fine channel."""
import numpy as np
from casacore.tables import table
O="/scratch/andre_csillaghy/paircars/out/1133236216_ch76-77_aia10s_iquv/20151204"
D="/scratch/andre_csillaghy/paircars/data"
def amp(path):
    t=table(path, ack=False); g=t.getcol("CPARAM"); f=t.getcol("FLAG"); t.close()
    a=np.abs(g); a[f]=np.nan
    return a  # (row, chan, pol)
for kind,path in [("CenA bandpass","%s/calibrators/caltables/calibrator_1133236576_ch_%d.bcal"),
                  ("selfcal bandpass","%s/1133236216_target/caltables/selfcal_1133236216_ch_%d.bcal"),
                  ("selfcal gain","%s/1133236216_target/caltables/selfcal_1133236216_ch_%d.gcal")]:
    for ch in (76,77):
        a=amp(path%(O,ch))
        print(f"{kind:17s} ch{ch}: shape {a.shape} median |g| {np.nanmedian(a):.4f}  pol XX {np.nanmedian(a[...,0]):.4f} YY {np.nanmedian(a[...,-1]):.4f}  flagged {np.isnan(a).mean()*100:.1f}%  per-chan median {np.round(np.nanmedian(a,axis=(0,2)),3).tolist()}")
for name,ms in [("Sun","%s/1133236216_ch76-77/1133236216_ch76-77.ms"%D),("CenA","%s/1133236576_ch76-77/1133236576_ch76-77.ms"%D)]:
    t=table(ms,ack=False); n=t.nrows(); sub=t.query("ANTENNA1!=ANTENNA2", columns="DATA,FLAG", limit=min(n,400000)); d=sub.getcol("DATA"); fl=sub.getcol("FLAG"); sub.close()
    sw=table(ms+"/SPECTRAL_WINDOW",ack=False); fr=sw.getcol("CHAN_FREQ")[0]/1e6; sw.close(); t.close()
    a=np.abs(d).astype(float); a[fl]=np.nan
    m=np.nanmedian(a[...,[0,3]],axis=(0,2)); ff=np.isnan(a[...,0]).mean(0)*100
    print(f"{name} raw |V| median per channel (cross-corr, XX+YY):")
    for x,y,z in zip(fr,m,ff): print(f"   {x:8.3f} MHz  {y:9.3f}  flagged {z:5.1f}%")
