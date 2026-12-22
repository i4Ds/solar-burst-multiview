import numpy as np, matplotlib; matplotlib.use('agg'); import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm
from matplotlib.patches import Circle
from solarburst.maps import load_sub_cube
from solarburst.bursts import _filter_psf, _n_runs, pixels_per_beam, mad_std
P='/private/tmp/claude-501/s/004176630413/scratchpad/paperpdf/'
BOX={108:(185,5,579,400),240:(185+3*452,5+413,579+3*452,400+413)}
pap=plt.imread(P+'fig7.jpeg')
fig,ax=plt.subplots(2,4,figsize=(16,8))
for row,(ch,mhz) in enumerate((('084-085',108),('187-188',240))):
    s=load_sub_cube(f'/Users/csillag/Projects/solar-burst-multiview/data/sharma_remake/Tb_20151203_{ch}_ours.npz'); c=s['cube']
    y,x=np.mgrid[:200,:200]; r=np.hypot(x-99.5,y-99.5)*50; off=r>1800; disc=r<s['rsun_arcsec']
    sig=np.array([1.4826*np.nanmedian(np.abs(f[off]-np.nanmedian(f[off]))) for f in c])
    ok=np.isfinite(sig)&(sig>1); med=np.median(sig[ok]); mad=1.4826*np.median(np.abs(sig[ok]-med)); ok&=sig<med+5*mad
    d=np.nan_to_num(c[ok]); sm=sig[ok][:,None,None]; npb=pixels_per_beam(s['bmaj_deg'],s['bmin_deg'],50.0)
    st=mad_std(d,axis=0)[None]
    res={}
    for name,dd,thr in (('ours: 5σ_map and 6σ_time',d,np.maximum(5*sm,6*st)),('6σ_map only',d,6*sm+0*st),('6σ_map only, cube × −1 (noise)',-d,6*sm+0*st)):
        det=_filter_psf((dd>thr)&(dd>0),dd,thr,npb); n=_n_runs(det).astype(float); res[name]=n
        print(mhz,f'{name:32s} events on disc {int(n[disc].sum()):6d}  off-Sun(>1800") {int(n[off].sum()):5d}')
    for a,(name,n) in zip(ax[row],res.items()):
        im=a.imshow(np.ma.masked_less_equal(n,0),origin='lower',extent=[-5000,5000,-5000,5000],cmap='YlOrBr',norm=LogNorm(1,100),interpolation='nearest')
        a.add_patch(Circle((0,0),s['rsun_arcsec'],fill=False,color='k',lw=.8)); a.set_xlim(-2500,2500); a.set_ylim(-2500,2500); a.set_title(f'{mhz} MHz, {name}\n{int(n[disc].sum())} pixel-events on disc',fontsize=9)
    x0,y0,x1,y1=BOX[mhz]; ax[row,3].imshow(pap[y0:y1,x0:x1]); ax[row,3].set_axis_off(); ax[row,3].set_title(f'Sharma et al. 2022 Fig. 7A, {mhz} MHz',fontsize=9)
fig.colorbar(im,ax=ax[:,:3],shrink=.6,label='events per pixel (not scaled per beam)')
fig.suptitle('Count maps under two readings of criterion 2 (§4.3); 240 MHz is one scan only (5 min), 108 MHz all six',fontsize=11)
fig.savefig('/private/tmp/claude-501/s/004176630413/scratchpad/dd_sigmap.png',dpi=85,bbox_inches='tight')
