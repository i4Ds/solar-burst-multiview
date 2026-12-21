"""Deep dive 26 March 2015, check 3: the cross-hand phase P-AIRCARS solved on the calibrator,
per coarse channel and fine channel, from calibrator_<cal>_ch_<n>.kcrosscal.
Writes a TSV: obsid, channel, fine-channel MHz, phase (deg, median over antennas), flagged fraction,
spread over antennas (deg)."""
import glob, re, sys
import numpy as np
from casacore.tables import table
obsid, out = sys.argv[1], sys.argv[2]
rows = []
for kc in sorted(glob.glob(f"/scratch/andre_csillaghy/paircars/out/qs2_{obsid}_ch*/*/calibrators/caltables/calibrator_*_ch_*.kcrosscal")):
    ch = int(re.search(r"_ch_(\d+)\.kcrosscal", kc).group(1))
    with table(kc, ack=False) as t:
        col = "CPARAM" if "CPARAM" in t.colnames() else "FPARAM"
        v = t.getcol(col); fl = t.getcol("FLAG")
    with table(kc + "/SPECTRAL_WINDOW", ack=False) as s:
        f = s.getcol("CHAN_FREQ")[0] / 1e6
    ph = np.degrees(np.angle(v[..., 0])) if col == "CPARAM" else v[..., 0]
    ph = np.where(fl[..., 0], np.nan, ph)               # (row, chan)
    for k in range(ph.shape[1]):
        p = ph[:, k]
        good = np.isfinite(p)
        med = np.degrees(np.angle(np.nanmean(np.exp(1j * np.radians(p[good]))))) if good.any() else np.nan
        spread = np.nanstd((p[good] - med + 180) % 360 - 180) if good.any() else np.nan
        rows.append((obsid, ch, f"{f[k]:.4f}", f"{med:.1f}", f"{1 - good.mean():.2f}", f"{spread:.1f}", int(good.sum())))
with open(out, "w") as fh:
    fh.write("obsid\tch\tmhz\tphase_deg\tflagged\tspread_deg\tn_rows\n")
    for r in rows: fh.write("\t".join(map(str, r)) + "\n")
print(len(rows), "rows")
