#!/usr/bin/env python3
"""17 Sep 2014 deep dive: the D (full-Jones) tables of the pipeline's polarisation self-cal.

For every round and both channels of the reference run (wt_1094959208_ch139-140), per correlation
of the 2x2 Jones matrix: median |g| over antennas, and the phase coherence |sum g| / sum |g|
(1 = all antennas have the same phase, 0 = random phases). Writes a JSON next to the figures.
P-AIRCARS's normalisation (calibration.py quartical_matrix_normalize, Kansabanik et al. 2022 eq. 21)
divides g by X = (sum g^H)^-1 (sum g^H g): when the phases are incoherent, sum g^H is small, X is
large, and the normalised gains come out small. Run in the P-AIRCARS env (daskms).
"""
import glob, json, os, re, sys
import numpy as np
from daskms.experimental.zarr import xds_from_zarr

W = glob.glob(f"/scratch/{os.environ['USER']}/paircars/work/wt_1094959208_ch139-140/20140917/*_target")[0]
out = {}
for c in (139, 140):
    for d in sorted(glob.glob(f"{W}/selfcal_1094959208_ch_{c}_t_*_selfcal_pol/*_selfcal_*.dcal"),
                    key=lambda p: int(re.search(r"_selfcal_(\d+)\.dcal", p).group(1))):
        r = int(re.search(r"_selfcal_(\d+)\.dcal", d).group(1))
        x = xds_from_zarr(f"{d}::D")[0]
        g = x.gains.values.astype(complex)          # time, chan, ant, dir, corr
        fl = x.gain_flags.values.astype(bool)
        g[fl] = np.nan
        rec = {}
        for k, name in enumerate(("xx", "xy", "yx", "yy")):
            a = g[..., k]
            amp = np.nanmedian(np.abs(a), axis=(0, 2, 3))           # per channel
            coh = np.abs(np.nansum(a, axis=2)) / np.nansum(np.abs(a), axis=2)
            rec[name] = dict(med_amp=amp.tolist(), coherence=np.nanmedian(coh, axis=(0, 2)).tolist())
        rec["nchan"] = int(g.shape[1]); rec["nant_ok"] = int((~fl[0, 0, :, 0]).sum())
        out[f"{c}_r{r}"] = rec
        print(c, r, {k: (round(float(np.nanmedian(v["med_amp"])), 3), round(float(np.nanmedian(v["coherence"])), 3))
                     for k, v in rec.items() if isinstance(v, dict)}, flush=True)
dst = sys.argv[1] if len(sys.argv) > 1 else f"/scratch/{os.environ['USER']}/qs/deepdive/1094959208/wt/dtable.json"
json.dump(out, open(dst, "w"), indent=1)
print("DTABLE_OK", dst)
