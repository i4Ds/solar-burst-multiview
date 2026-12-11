"""4 Dec 2015, pair 76-77 (97.28 / 98.56 MHz): follow both channels through every P-AIRCARS step of the
keep-intermediates rerun (TAG 1133236216_ch76-77_keep, Cen A interference flagged).

Writes ~/mwa/ch77/steps.npz (numbers + per-round images) and prints a table.
Run: srun -M calc-cpu -n 1 bash -c 'source ~/paircars/env.sh; python ~/mwa/ch77/steps.py' > ~/mwa/ch77/steps.log
"""
import glob, os
import numpy as np
from casacore.tables import table
from astropy.io import fits

W = glob.glob("/scratch/andre_csillaghy/paircars/work/1133236216_ch76-77_keep/20151204/*_target")[0]
O = "/scratch/andre_csillaghy/paircars/out/1133236216_ch76-77_keep/20151204"
D = "/scratch/andre_csillaghy/paircars/data"
CAL = "calibrator_1133236576_ch_{c}_t_20151204035639_20151204035711"
SC = "selfcal_1133236216_ch_{c}_t_20151204035005_20151204035405"
TG = "target_1133236216_ch_{c}_t_20151204035005_20151204035447"
out = {}


def put(k, v):
    out[k] = np.asarray(v)


def cols(ms):
    t = table(ms, ack=False); c = t.colnames(); t.close(); return c


def vis_amp(ms, col, lo=None, hi=None, nmax=1_500_000):
    """Median |V| (XX,YY mean) per fine channel over cross-correlations with lo<|b|<hi metres."""
    t = table(ms, ack=False)
    n = min(t.nrows(), nmax)
    a1 = t.getcol("ANTENNA1", 0, n); a2 = t.getcol("ANTENNA2", 0, n)
    uvw = t.getcol("UVW", 0, n); L = np.hypot(uvw[:, 0], uvw[:, 1])
    s = a1 != a2
    if lo is not None:
        s &= (L > lo) & (L < hi)
    d = t.getcol(col, 0, n)[s]; fl = t.getcol("FLAG", 0, n)[s]; t.close()
    a = np.abs(d[..., [0, 3]]).astype(float); a[fl[..., [0, 3]]] = np.nan
    return np.nanmedian(a.mean(-1), 0)


def stokesI_vis(ms, col, lo, hi, nmax=1_500_000):
    """Median Re((XX+YY)/2) per fine channel on short baselines (≈ total flux for a resolved-out-free source)."""
    t = table(ms, ack=False)
    n = min(t.nrows(), nmax)
    a1 = t.getcol("ANTENNA1", 0, n); a2 = t.getcol("ANTENNA2", 0, n)
    uvw = t.getcol("UVW", 0, n); L = np.hypot(uvw[:, 0], uvw[:, 1])
    s = (a1 != a2) & (L > lo) & (L < hi)
    d = t.getcol(col, 0, n)[s]; fl = t.getcol("FLAG", 0, n)[s]; t.close()
    I = 0.5 * (d[..., 0] + d[..., 3]); I = np.abs(I).astype(float); I[fl[..., 0] | fl[..., 3]] = np.nan
    return np.nanmedian(I, 0)


def freqs(ms):
    t = table(ms + "/SPECTRAL_WINDOW", ack=False); f = t.getcol("CHAN_FREQ")[0] / 1e6; t.close(); return f


def cal_amp(path):
    t = table(path, ack=False); g = t.getcol("CPARAM"); f = t.getcol("FLAG"); t.close()
    a = np.abs(g).astype(float); a[f] = np.nan
    return a  # row, chan, pol


def img_stats(fn, plane=0):
    h = fits.open(fn)[0]; d = np.squeeze(h.data).astype(float)
    if d.ndim == 3:
        d = d[plane]
    hd = h.header
    pix = abs(hd["CDELT1"]) * 3600
    bpix = np.pi * hd["BMAJ"] * hd["BMIN"] * 3600 ** 2 / (4 * np.log(2)) / pix ** 2
    ny, nx = d.shape
    yy, xx = np.mgrid[:ny, :nx]
    py, px = np.unravel_index(np.nanargmax(d), d.shape)
    # flux within 2 R_sun (1916") of the image centre (the Sun is the phase centre)
    r = np.hypot(xx - (hd["CRPIX1"] - 1), yy - (hd["CRPIX2"] - 1)) * pix
    flux = np.nansum(d[r < 1916]) / bpix
    return dict(peak=np.nanmax(d), flux=flux, bmaj=hd["BMAJ"] * 3600, bmin=hd["BMIN"] * 3600, img=d, pix=pix)


for c in (76, 77):
    p = f"c{c}_"
    # ---- 1. Cen A: raw data, sky model, corrected
    cms = f"{W}/{CAL.format(c=c)}.ms"
    put(p + "cal_freq", freqs(cms))
    cc = cols(cms); print(c, "Cen A columns:", cc)
    for col in ("DATA", "MODEL_DATA", "CORRECTED_DATA"):
        if col in cc:
            put(p + "cal_" + col, vis_amp(cms, col))
    # ---- 2. Cen A bandpass: per round, final, attenuation-scaled
    for tag, path in [("bp_r1", f"{W}/{CAL.format(c=c)}_round_1.bcal"), ("bp_r2", f"{W}/{CAL.format(c=c)}_round_2.bcal"),
                      ("bp_final", f"{O}/calibrators/caltables/calibrator_1133236576_ch_{c}.bcal"),
                      ("bp_att", f"{O}/calibrators/caltables/calibrator_1133236576_ch_{c}.bcal.att14.0")]:
        if os.path.exists(path):
            a = cal_amp(path); put(p + tag, np.nanmedian(a, axis=(0, 2)))
    # ---- 3. Sun before self-cal: raw DATA and basic-cal CORRECTED_DATA (short baselines)
    sms = f"{W}/{SC.format(c=c)}.ms"
    put(p + "sun_freq", freqs(sms))
    sc = cols(sms); print(c, "selfcal-input columns:", sc, "markers:", [x for x in os.listdir(sms) if x.startswith(".")])
    for col in ("DATA", "CORRECTED_DATA", "MODEL_DATA"):
        if col in sc:
            put(p + "sun_" + col, stokesI_vis(sms, col, 10, 100))
    # ---- 4. intensity self-cal rounds: gains, bandpass, images
    di = f"{W}/{SC.format(c=c)}_selfcal_int"
    stem = f"{di}/intselfcal_{SC.format(c=c)}"
    for r in range(20):
        g = f"{stem}_selfcal_{r}.gcal"
        if not os.path.exists(g):
            break
        a = cal_amp(g); put(p + f"int{r}_g", [np.nanmedian(a), np.nanmean(np.isnan(a))])
        b = f"{stem}_selfcal_{r}.bcal"
        if os.path.exists(b):
            put(p + f"int{r}_b", np.nanmedian(cal_amp(b), axis=(0, 2)))
        st = img_stats(f"{stem}_selfcal_{r}_I_image.fits")
        for k in ("peak", "flux", "bmaj", "bmin", "img", "pix"):
            put(p + f"int{r}_{k}", st[k])
    # intensity self-cal MS: DATA (= basic-cal corrected, split) and CORRECTED after last round
    ims = f"{stem}.ms"
    for col in ("DATA", "CORRECTED_DATA", "MODEL_DATA"):
        if col in cols(ims):
            put(p + "int_" + col, stokesI_vis(ims, col, 10, 100))
    # ---- 5. polarisation self-cal rounds: images (Stokes I plane)
    dp = f"{W}/{SC.format(c=c)}_selfcal_pol"
    pstem = f"{dp}/polselfcal_intselfcal_{SC.format(c=c)}"
    for r in range(20):
        f = f"{pstem}_selfcal_{r}_IQUV_image.fits"
        if not os.path.exists(f):
            break
        st = img_stats(f, 0)
        for k in ("peak", "flux", "img"):
            put(p + f"pol{r}_{k}", st[k])
    # ---- 6. final self-cal tables in out/
    for tag in ("gcal", "bcal"):
        a = cal_amp(f"{O}/1133236216_target/caltables/selfcal_1133236216_ch_{c}.{tag}")
        put(p + "fin_" + tag, np.nanmedian(a, axis=(0, 2)))
    # ---- 7. calibrated target MS
    tms = f"{O}/1133236216_target/calibrated_ms/{TG.format(c=c)}.ms"
    tc = cols(tms); print(c, "calibrated target columns:", tc)
    for col in ("DATA", "CORRECTED_DATA"):
        if col in tc:
            put(p + "tgt_" + col, stokesI_vis(tms, col, 10, 100))
    # ---- 8. final images: before / after primary-beam correction
    idir = glob.glob(f"{O}/1133236216_target/imagedir_*_iquv")[0]
    for tag, sub in (("img", "images"), ("pbc", "pbcor_images")):
        mhz = {76: "97.28", 77: "98.56"}[c]
        f = glob.glob(f"{idir}/{sub}/*freq_{mhz}_*.fits")[0]
        st = img_stats(f, 0)
        for k in ("peak", "flux", "img"):
            put(p + f"{tag}_{k}", st[k])

np.savez_compressed(os.path.expanduser("~/mwa/ch77/steps.npz"), **out)
print("\n==== 98.56/97.28 ratios ====")
def r(k):
    a, b = out.get("c77_" + k), out.get("c76_" + k)
    if a is None or b is None:
        return None
    return np.nanmedian(a) / np.nanmedian(b)
for k in sorted({k[4:] for k in out if k.startswith("c76_")}):
    if k.endswith("_img") or k.endswith("freq"):
        continue
    v = r(k)
    if v is not None:
        print(f"{k:22s} 97.28: {np.round(np.atleast_1d(out['c76_'+k]),3).tolist()}\n{'':22s} 98.56: {np.round(np.atleast_1d(out['c77_'+k]),3).tolist()}  ratio {v:.3f}")
