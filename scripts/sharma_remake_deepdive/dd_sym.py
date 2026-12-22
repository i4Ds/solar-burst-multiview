import numpy as np, matplotlib; matplotlib.use('agg'); import matplotlib.pyplot as plt
from matplotlib.patches import Circle
from solarburst.maps import load_sub_cube
from scipy.ndimage import uniform_filter
fig,ax=plt.subplots(2,3,figsize=(12,8))
for row,ch in enumerate(('084-085','187-188')):
    s=load_sub_cube(f'/Users/csillag/Projects/solar-burst-multiview/data/sharma_remake/Tb_20151203_{ch}_ours.npz'); c=s['cube']
    y,x=np.mgrid[:200,:200]; r=np.hypot(x-99.5,y-99.5)*50; off=r>1800; disc=r<s['rsun_arcsec']
    sig=np.array([1.4826*np.nanmedian(np.abs(f[off]-np.nanmedian(f[off]))) for f in c])
    ok=np.isfinite(sig)&(sig>1); med=np.median(sig[ok]); mad=1.4826*np.median(np.abs(sig[ok]-med)); ok&=sig<med+5*mad
    z=c[ok]/sig[ok][:,None,None]
    pos=(z>5).sum(0).astype(float); neg=(z<-5).sum(0).astype(float)
    k=int(round(np.sqrt(np.pi/4/np.log(2)*s['bmaj_deg']*s['bmin_deg'])*3600/50))  # one beam box
    P=uniform_filter(pos,k)*k*k; N=uniform_filter(neg,k)*k*k
    ex=(P-N)/np.sqrt(np.maximum(P+N,1))
    mhz={'084-085':108,'187-188':240}[ch]
    for a,(img,t,kw) in zip(ax[row],[(pos,f'{mhz} MHz: samples > +5 σ_map',dict(cmap='YlOrBr',vmin=0,vmax=np.percentile(pos[disc],99))),(neg,f'{mhz} MHz: samples < −5 σ_map',dict(cmap='YlGnBu',vmin=0,vmax=np.percentile(pos[disc],99))),(ex,f'{mhz} MHz: (pos − neg)/√(pos+neg), per beam',dict(cmap='RdBu_r',vmin=-6,vmax=6))]):
        im=a.imshow(img,origin='lower',extent=[-5000,5000,-5000,5000],interpolation='nearest',**kw); a.add_patch(Circle((0,0),s['rsun_arcsec'],fill=False,color='k',lw=.8)); a.set_xlim(-2500,2500); a.set_ylim(-2500,2500); a.set_title(t,fontsize=9); fig.colorbar(im,ax=a,shrink=.75)
    print(mhz,'frames',z.shape[0],'disc pos',int(pos[disc].sum()),'neg',int(neg[disc].sum()),'| beams on disc with excess > 4:', round(float((ex[disc]>4).sum()/(k*k)),1), 'with excess < -4:', round(float((ex[disc]<-4).sum()/(k*k)),1))
fig.suptitle('Our remake: are the >5σ samples on the disc real (positive only) or noise (both signs)?',fontsize=10)
fig.tight_layout(); fig.savefig('/private/tmp/claude-501/s/004176630413/scratchpad/dd_sym.png',dpi=90)
