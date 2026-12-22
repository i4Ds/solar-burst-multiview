import numpy as np, matplotlib; matplotlib.use('agg'); import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm
from matplotlib.patches import Circle
from solarburst.bursts import mad_std, _filter_psf, _n_runs, pixels_per_beam
from solarburst.maps import load_sub_cube
import sys
ch=sys.argv[1]
s=load_sub_cube(f'/Users/csillag/Projects/solar-burst-multiview/data/sharma_remake/Tb_20151203_{ch}_ours.npz'); c=s['cube']
y,x=np.mgrid[:200,:200]; r=np.hypot(x-99.5,y-99.5)*50; off=r>1800; disc=r<s['rsun_arcsec']
sig=np.array([1.4826*np.nanmedian(np.abs(f[off]-np.nanmedian(f[off]))) for f in c])
ok=np.isfinite(sig)&(sig>1); med=np.median(sig[ok]); mad=1.4826*np.median(np.abs(sig[ok]-med)); ok&=sig<med+5*mad
d=c[ok]; sm=sig[ok]
st=mad_std(d,axis=0); sd=np.nanstd(d,axis=0)
A=d>5*sm[:,None,None]; B=d>6*st[None]; Bstd=d>6*sd[None]
npb=pixels_per_beam(s['bmaj_deg'],s['bmin_deg'],50.0)
thr=np.maximum(6*st[None],5*sm[:,None,None]); AB=A&B; P=_filter_psf(AB,d,thr,npb)
rows=[('> 5 σ_map',A),('> 6 σ_time (MAD)',B),('> 6 σ_time (std)',Bstd),('both',AB),('both + size ≥ PSF',P)]
print(ch,'frames',d.shape[0],'σ_map median K',round(float(np.median(sm))),'npix/beam',round(npb,1))
print('σ_time on disc / σ_map: median',round(float(np.nanmedian(st[disc])/np.median(sm)),2),' off-Sun',round(float(np.nanmedian(st[off])/np.median(sm)),2))
fig,ax=plt.subplots(1,len(rows),figsize=(3.4*len(rows),3.6))
for a,(n,m) in zip(ax,rows):
    nd=m[:,disc].sum()/disc.sum(); no=m[:,off].sum()/off.sum()
    print(f'{n:22s} samples per pixel: disc {nd:8.3f}  off-Sun {no:8.3f}  ratio {nd/max(no,1e-9):6.1f}')
    cnt=_n_runs(m).astype(float)
    im=a.imshow(np.ma.masked_less_equal(cnt,0),origin='lower',extent=[-5000,5000,-5000,5000],cmap='YlOrBr',norm=LogNorm(1,100),interpolation='nearest')
    a.add_patch(Circle((0,0),s['rsun_arcsec'],fill=False,color='k',lw=.8)); a.set_xlim(-2500,2500); a.set_ylim(-2500,2500); a.set_title(n,fontsize=9); a.tick_params(labelsize=7)
fig.colorbar(im,ax=ax,shrink=.8,label='events per pixel')
fig.suptitle(f'{ch}: our remake, counts after each detection criterion of §4.3',fontsize=10)
fig.savefig(f'/private/tmp/claude-501/s/004176630413/scratchpad/dd_criteria_{ch}.png',dpi=90,bbox_inches='tight')
# S/N tails
z=(d/sm[:,None,None])
for lab,m in (('disc',disc),('off-Sun',off)):
    v=z[:,m].ravel(); v=v[np.isfinite(v)]
    print(lab,'fraction of samples above 3,4,5,6 σ_map:',[f'{np.mean(v>k):.2e}' for k in (3,4,5,6)],' below -3,-4,-5:',[f'{np.mean(v<-k):.2e}' for k in (3,4,5)])
