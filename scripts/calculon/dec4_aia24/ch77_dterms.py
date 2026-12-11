"""4 Dec 2015 pair 76-77: QuartiCal 'D' (diagonal complex) solutions of each polarisation self-cal round,
after P-AIRCARS's matrix normalisation. Per antenna |g_xx|, |g_yy|; and the median flux factor
1/(|g_i||g_j|) that applying them puts on the visibilities.
Run: srun -M calc-cpu -n 1 bash -c 'source ~/paircars/env.sh; python ~/mwa/ch77/dterms.py' > ~/mwa/ch77/dterms.log"""
import glob, os
import numpy as np
from daskms.experimental.zarr import xds_from_zarr
W = glob.glob("/scratch/andre_csillaghy/paircars/work/1133236216_ch76-77_keep/20151204/*_target")[0]
SC = "selfcal_1133236216_ch_{c}_t_20151204035005_20151204035405"
out = {}
for c in (76, 77):
    for r in range(10):
        t = f"{W}/{SC.format(c=c)}_selfcal_pol/polselfcal_intselfcal_{SC.format(c=c)}_selfcal_{r}.dcal"
        if not os.path.exists(t):
            break
        x = xds_from_zarr(f"{t}::D")[0]
        g = x.gains.values  # ntime, nchan, nant, ndir, ncorr
        fl = x.gain_flags.values.astype(bool)
        g = g.astype(complex); g[fl] = np.nan
        g = g[:, :, :, 0, :]  # ntime, nchan, nant, ncorr
        gxx, gyy = np.abs(g[..., 0]), np.abs(g[..., -1])
        out[f"c{c}_r{r}_gxx"] = gxx; out[f"c{c}_r{r}_gyy"] = gyy
        # flux factor for XX of baseline (i,j): 1/(|gxx_i||gxx_j|)
        fx = []; fy = []
        for ti in range(g.shape[0]):
            for fi in range(g.shape[1]):
                a = gxx[ti, fi]; b = gyy[ti, fi]
                ox = 1 / np.outer(a, a); oy = 1 / np.outer(b, b)
                iu = np.triu_indices(len(a), 1)
                fx.append(np.nanmedian(ox[iu])); fy.append(np.nanmedian(oy[iu]))
        print(f"ch{c} round {r}: shape {g.shape} flagged {np.isnan(gxx).mean()*100:4.1f}%  "
              f"median |gxx| {np.nanmedian(gxx):.3f} |gyy| {np.nanmedian(gyy):.3f}  "
              f"mean |gxx| {np.nanmean(gxx):.3f}  p05-p95 |gxx| {np.nanpercentile(gxx,5):.3f}-{np.nanpercentile(gxx,95):.3f}  "
              f"flux factor XX {np.nanmedian(fx):.3f} YY {np.nanmedian(fy):.3f}  offdiag {np.nanmedian(np.abs(g[...,1])):.3f}", flush=True)
np.savez_compressed(os.path.expanduser("~/mwa/ch77/dterms.npz"), **out)
