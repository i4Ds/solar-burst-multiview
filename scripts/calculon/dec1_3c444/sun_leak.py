"""Is the Sun in the calibrator data? For each coarse channel, phase-rotate the raw
cross-correlations (XX+YY, unflagged, |uv| < UVMAX wavelengths) to the Sun, to the
phase centre (the calibrator), and to 24 control directions at the Sun's distance
from the phase centre, and average (a dirty-image pixel, uncalibrated units).
With CALDIR: first divide by the Cen A bandpass of the matching coarse channel
(calibrator_1132966928_ch_<n>.bcal), so that phases are calibrated.
Usage: python sun_leak.py [--cal CALDIR] [--uvmax L] MS [MS ...]"""
import sys, glob, re
import numpy as np
from casacore.tables import table
from astropy.time import Time
from astropy.coordinates import get_sun, SkyCoord, EarthLocation, AltAz
import astropy.units as u

args = sys.argv[1:]; CALDIR = None; UVMAX = 200.0
while args and args[0].startswith("--"):
    k, v = args[0], args[1]; args = args[2:]
    if k == "--cal": CALDIR = v
    if k == "--uvmax": UVMAX = float(v)
MWA = EarthLocation(lat=-26.703319 * u.deg, lon=116.67081 * u.deg, height=377 * u.m)

def lmn(ra, dec, ra0, dec0):
    l = np.cos(dec) * np.sin(ra - ra0)
    m = np.sin(dec) * np.cos(dec0) - np.cos(dec) * np.sin(dec0) * np.cos(ra - ra0)
    n = np.sin(dec) * np.sin(dec0) + np.cos(dec) * np.cos(dec0) * np.cos(ra - ra0)
    return l, m, n

SIGN = +1
def pix(vis, uvw_l, l, m, n):
    ph = np.exp(SIGN * 2j * np.pi * (uvw_l[..., 0] * l + uvw_l[..., 1] * m + uvw_l[..., 2] * (n - 1)))
    return np.abs(np.nanmean(vis * ph))

for ms in args:
    f = table(f"{ms}/FIELD", ack=False); ra0, dec0 = f.getcol("PHASE_DIR")[0, 0]; f.close()
    s = table(f"{ms}/SPECTRAL_WINDOW", ack=False); fr = s.getcol("CHAN_FREQ")[0]; s.close()
    t = table(ms, ack=False)
    q = t.query("ANTENNA1 != ANTENNA2", columns="TIME,UVW,DATA,FLAG,ANTENNA1,ANTENNA2")
    tm = q.getcol("TIME"); uvw = q.getcol("UVW"); d = q.getcol("DATA"); fl = q.getcol("FLAG")
    a1 = q.getcol("ANTENNA1"); a2 = q.getcol("ANTENNA2"); q.close(); t.close()
    if CALDIR:
        c0 = int(re.findall(r"_ch(\d+)-", ms)[0]); nc = len(fr) // 2
        for k in range(2):
            b = table(f"{CALDIR}/calibrator_1132966928_ch_{c0 + k}.bcal", ack=False)
            g = b.getcol("CPARAM"); gf = b.getcol("FLAG"); ant = b.getcol("ANTENNA1"); b.close()
            bs = table(f"{CALDIR}/calibrator_1132966928_ch_{c0 + k}.bcal/SPECTRAL_WINDOW", ack=False)
            bf = bs.getcol("CHAN_FREQ")[0]; bs.close()
            G = np.full((ant.max() + 1, nc, 2), np.nan, complex)  # MS channels without a solution stay NaN
            idx = [int(np.argmin(np.abs(fr[k * nc:(k + 1) * nc] - x))) for x in bf]
            G[ant[:, None], np.array(idx)[None, :]] = np.where(gf, np.nan, g)
            sl = slice(k * nc, (k + 1) * nc)
            for p, pp in ((0, 0), (3, 1)):
                d[:, sl, p] /= G[a1][:, :, pp] * np.conj(G[a2][:, :, pp])
    tmid = Time(np.median(tm) / 86400.0, format="mjd", scale="utc")
    # geocentric direction (GCRS RA/Dec; .icrs would be seen from the barycentre, which lies near the Sun)
    _s = get_sun(tmid); sun = SkyCoord(_s.ra, _s.dec, frame="icrs")
    sa = get_sun(tmid).transform_to(AltAz(obstime=tmid, location=MWA))
    pc = SkyCoord(ra0 * u.rad, dec0 * u.rad)
    pa = pc.transform_to(AltAz(obstime=tmid, location=MWA))
    sep = pc.separation(sun)
    v = 0.5 * (d[..., 0] + d[..., 3]); v[fl[..., 0] | fl[..., 3] | ~np.isfinite(v)] = np.nan
    # control directions: same separation, other position angles
    pas = sun.position_angle(pc)  # unused, just keep the separation
    ctrl = [pc.directional_offset_by(a * u.deg, sep) for a in np.arange(0, 360, 15)]
    lam = 299792458.0 / fr
    print(f"# {ms.split('/')[-1]}  {tmid.isot}  calibrator alt {pa.alt.deg:.1f} az {pa.az.deg:.1f}; "
          f"Sun alt {sa.alt.deg:.1f} az {sa.az.deg:.1f}; separation {sep.deg:.1f} deg")
    # two coarse channels per MS
    nc = len(fr) // 2
    for k in range(2):
        sl = slice(k * nc, (k + 1) * nc)
        uvw_l = uvw[:, None, :] / lam[None, sl, None]
        short = np.hypot(uvw_l[..., 0], uvw_l[..., 1]) < UVMAX
        vv = np.where(short, v[:, sl], np.nan)
        L = lambda c: lmn(c.ra.rad, c.dec.rad, ra0, dec0)
        p_cal = pix(vv, uvw_l, 0.0, 0.0, 1.0)
        p_sun = pix(vv, uvw_l, *L(sun))
        # both phase-sign conventions, on a 5 x 5 grid of 1 deg around the Sun (allows for position errors)
        grid = [sun.directional_offset_by(pa_ * u.deg, r * u.deg) for r in (0, 1, 2) for pa_ in range(0, 360, 45)]
        best = {}
        for sg in (+1, -1):
            SIGN = sg; best[sg] = max(pix(vv, uvw_l, *L(c)) for c in grid)
            ctl = np.array([pix(vv, uvw_l, *L(c)) for c in ctrl]); best[sg] = (best[sg], np.median(ctl), ctl.max())
        SIGN = +1
        p_ctl = np.array([pix(vv, uvw_l, *L(c)) for c in ctrl])
        print(f"{fr[sl].mean()/1e6:7.2f} MHz  calibrator {p_cal:9.3g}  Sun {p_sun:9.3g}  "
              f"control median {np.median(p_ctl):9.3g} max {p_ctl.max():9.3g}  Sun/cal {p_sun/p_cal:6.2f} | near-Sun max (+) {best[1][0]:8.3g} ctl {best[1][1]:7.3g}/{best[1][2]:7.3g}  (-) {best[-1][0]:8.3g} ctl {best[-1][1]:7.3g}/{best[-1][2]:7.3g}")
