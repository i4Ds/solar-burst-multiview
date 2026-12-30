import glob, json, re, sys, numpy as np
from astropy.io import fits
out = {}; keep = {}
for d in sorted(glob.glob('/scratch/andre_csillaghy/paircars/out/qs2_1416628816_ch*/20241126/1416628816_target/imagedir_f_1.28_t_10.0_pol_IQUV_*/pbcor_images')):
    for p in sorted(glob.glob(d + '/time_*_pol_IQUV_pbcor.fits')):
        t, f = re.search(r'time_([\d.]+)_freq_([\d.]+)', p).groups()
        h = fits.open(p); a = np.squeeze(h[0].data); hd = h[0].header
        if a.ndim != 3: continue
        I, Q, U, V = a[0], a[1], a[2], a[3]
        ny, nx = I.shape; cx, cy = hd['CRPIX1'] - 1, hd['CRPIX2'] - 1
        dx = abs(hd['CDELT1']) * 3600
        y, x = np.mgrid[:ny, :nx]; r = np.hypot(x - cx, y - cy) * dx / 960.
        disk = r < 1.0; off = (r > 2.5) & (r < 3.5)
        Id = I[disk]; Vd = V[disk]
        sel = disk & (I > 0.5 * np.nanmedian(Id))
        rec = dict(t=t, mhz=float(f), I_med=float(np.nanmedian(Id)), V_med=float(np.nanmedian(Vd)),
                   absV_med=float(np.nanmedian(np.abs(Vd))), I_max=float(np.nanmax(Id)),
                   V_max=float(np.nanmax(np.abs(Vd))), I_off_rms=float(np.nanstd(I[off])), V_off_rms=float(np.nanstd(V[off])),
                   nsel=int(sel.sum()), vi_med=float(np.nanmedian(np.abs(V[sel]) / I[sel])) if sel.sum() else None,
                   corr=float(np.corrcoef(I[disk].ravel(), V[disk].ravel())[0, 1]),
                   ifrac_neg=float(np.mean(Id < 0)), bunit=hd.get('BUNIT'))
        out.setdefault(f, []).append(rec)
        if t.startswith('20241126040105'):
            s = slice(None, None, 1)
            m = r < 2.0
            yy, xx = np.where(m); y0, y1, x0, x1 = yy.min(), yy.max() + 1, xx.min(), xx.max() + 1
            keep[f] = np.stack([I[y0:y1, x0:x1], V[y0:y1, x0:x1]]).astype('float32'); keep[f + '_dx'] = np.float32(dx)
json.dump(out, open('vi.json', 'w'), indent=0)
np.savez_compressed('maps_040105.npz', **keep)
print('done', len(out))
