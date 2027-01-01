import sys, numpy as np, glob, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from astropy.io import fits
from matplotlib.patches import Circle
sys.path.insert(0,'src'); from solarburst.maps import beam_solid_angle_sr
K,C=1.380649e-23,299792458.0
S='/private/tmp/claude-501/s/516333244680/scratchpad/sep30/s2/'
fs=[('4 s map, ch 125 (160 MHz), clean calibrator, at the burst peak', glob.glob('data/october_review/1348547272_ch125_peak4s/maps_peak4s/*.fits')[0]),
    ('2 s frame 04:28:19 (weakest), ch 116 (148 MHz)', glob.glob(S+'*042819.0*')[0]),
    ('2 s frame 04:29:07 (after the burst), ch 116', glob.glob(S+'*042907.0*')[0])]
fig,ax=plt.subplots(2,3,figsize=(15,9.5),constrained_layout=True)
for j,(lbl,f) in enumerate(fs):
    h=fits.open(f)[0]; d=np.squeeze(h.data).astype(float); H=h.header; print(f, d.shape); d=d[0] if d.ndim==3 else d
    nu=H['CRVAL3'] if 'FREQ' in str(H.get('CTYPE3','')) else float(f.split('freq_')[1].split('_')[0])*1e6
    k=1e-26*C**2/(2*K*nu**2*beam_solid_angle_sr(H['BMAJ'],H['BMIN']))/1e6
    tb=d*k; ny,nx=tb.shape
    x=(np.arange(nx)+1-H['CRPIX1'])*H['CDELT1']+H['CRVAL1']; y=(np.arange(ny)+1-H['CRPIX2'])*H['CDELT2']+H['CRVAL2']
    X,Y=np.meshgrid(x,y); r=np.hypot(X,Y)
    off=tb[(r>3*958)&(r<7*958)]; rms=1.4826*np.nanmedian(np.abs(off-np.nanmedian(off)))
    pk=np.nanmax(tb); ext=[x[0],x[-1],y[0],y[-1]]
    a=ax[0,j]; im=a.imshow(tb,origin='lower',extent=ext,cmap='jet',vmin=0,vmax=pk)
    a.set_title(f"{lbl}\nscale 0–{pk:.0f} MK (the burst)",fontsize=9)
    a=ax[1,j]; im2=a.imshow(tb,origin='lower',extent=ext,cmap='jet',vmin=-2,vmax=2)
    a.set_title(f"same map, scale −2 to 2 MK (quiet Sun ~1 MK)\noff-Sun noise {rms:.2f} MK; burst/noise {pk/rms:.0f}",fontsize=9)
    for a in ax[:,j]:
        a.add_patch(Circle((0,0),958,fill=False,color='w',lw=1)); a.set_xlim(-2500,2500); a.set_ylim(-2500,2500); a.set_aspect('equal')
    print(lbl, pk, rms)
fig.colorbar(im2,ax=ax[1,:],fraction=0.02,label='T_B (MK)')
fig.suptitle("30 Sep 2022: where is the quiet Sun? Top: as on the burst scale. Bottom: the same maps on a quiet-Sun scale. White circle = photosphere. October P-AIRCARS maps. Made 1 Jan 2027",fontsize=10)
fig.savefig('figures/active/sep30_quiet_sun_background.png',dpi=90)
