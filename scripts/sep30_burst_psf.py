import numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from astropy.io import fits; from astropy.time import Time
from astropy.coordinates import EarthLocation, AltAz, get_sun
import astropy.units as u
import sys; h=fits.open(sys.argv[1] if len(sys.argv)>1 else '1348547272.metafits'); t=h[1].data
ok=t['Flag'][::2]==0; n=t['North'][::2][ok]; e=t['East'][::2][ok]; z=t['Height'][::2][ok]
loc=EarthLocation(lat=-26.703319*u.deg, lon=116.67081*u.deg, height=377*u.m)
tt=Time('2022-09-30T04:28:31'); s=get_sun(tt).transform_to(AltAz(obstime=tt,location=loc))
el,az=s.alt.rad,s.az.rad
# baseline (E,N,U) -> (u,v) for source at az,el (az from N through E)
i,j=np.triu_indices(len(n),1); dE=e[i]-e[j]; dN=n[i]-n[j]; dU=z[i]-z[j]
uu=dE*np.cos(az)-dN*np.sin(az)
vv=-dE*np.sin(el)*np.sin(az)-dN*np.sin(el)*np.cos(az)+dU*np.cos(el)
uu=np.r_[uu,-uu]; vv=np.r_[vv,-vv]
print(f"Sun el {np.degrees(el):.1f} az {np.degrees(az):.1f}; tiles used {ok.sum()}; max projected {np.hypot(uu,vv).max():.0f} m")
N=1024; cell=6/3600  # deg
def psf(f, w):
    lam=3e8/(f*1e6); U=uu/lam; V=vv/lam
    du=1/(N*np.radians(cell))
    iu=np.round(U/du).astype(int)%N; iv=np.round(V/du).astype(int)%N
    G=np.zeros((N,N)); np.add.at(G,(iv,iu),1.0)
    if w=='natural': W=G
    else:
        r={'briggs 0':0,'briggs -1':-1,'uniform':-5}[w]
        f2=(5*10**(-r))**2/ (np.sum(G**2)/np.sum(G))
        W=np.where(G>0,G/(1+G*f2),0)
    P=np.real(np.fft.fftshift(np.fft.ifft2(W))); P/=P.max(); return P
def fwhm(P):
    c=N//2; m=P>0.5
    from scipy import ndimage
    lab,_=ndimage.label(m); m=lab==lab[c,c]
    y,x=np.nonzero(m); y=(y-c)*6.; x=(x-c)*6.
    C=np.cov(np.vstack([x,y])); ev=np.linalg.eigvalsh(C)
    # area of ellipse at half max: pi/4*a*b = n*36 ; axis ratio from eigvals
    A=m.sum()*36; q=np.sqrt(ev[1]/ev[0]); b=np.sqrt(4*A/np.pi/q); return b*q,b
def side(P):
    c=N//2; yy,xx=np.indices(P.shape); r=np.hypot(yy-c,xx-c)*6
    return P[(r>600)&(r<3000)].max(), np.abs(P[(r>600)&(r<3000)]).std()
ws=['natural','briggs 0','briggs -1','uniform']; fs=[129.3,160.0,239.4]
fig,ax=plt.subplots(len(fs),len(ws),figsize=(13,10))
rows=[]
for a,f in enumerate(fs):
    for b,w in enumerate(ws):
        P=psf(f,w); M,mi=fwhm(P); sl,sr=side(P); rows.append((f,w,M,mi,sl))
        c=N//2; k=60
        ax[a,b].imshow(P[c-k:c+k,c-k:c+k],origin='lower',cmap='jet',vmin=-0.1,vmax=1,extent=[-k*6,k*6,-k*6,k*6])
        ax[a,b].contour(P[c-k:c+k,c-k:c+k],[0.5],colors='w',extent=[-k*6,k*6,-k*6,k*6],origin='lower')
        ax[a,b].set_title(f"{f:.0f} MHz, {w}\nFWHM {M:.0f}\"×{mi:.0f}\", max sidelobe {sl:.2f}",fontsize=9)
        ax[a,b].set_xlabel('arcsec',fontsize=8)
fig.suptitle(f"30 Sep 2022 (1348547272), 04:28:31 UT: MWA beam (PSF) for the Sun at elevation {np.degrees(el):.0f}°, "
             f"{ok.sum()} good tiles, one 0.25 s snapshot. Simulated from tile positions. Made 1 Jan 2027",fontsize=10)
fig.tight_layout(); fig.savefig('/Users/csillag/Projects/solar-burst-multiview/.claude/worktrees/gallant-spence-d7bc70/figures/active/sep30_burst_psf.png',dpi=110)
for r in rows: print(f"{r[0]:6.1f} {r[1]:10s} {r[2]:5.0f} x {r[3]:4.0f}  sidelobe {r[4]:.2f}")
