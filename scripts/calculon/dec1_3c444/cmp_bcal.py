"""Compare calibrator bandpass amplitudes per coarse channel: 3C444 (all-channel
run) vs Cen A (per-pair qs2 runs), 1 Dec 2015. Prints median |g| over unflagged
antennas, fine channels and both pols, plus the fraction flagged."""
import glob, os, re, sys
import numpy as np
from casacore.tables import table

P = "/scratch/andre_csillaghy/paircars/out"
R3 = f"{P}/1132976944_allch_2s_3c444_nopolcal/20151201/calibrators/caltables"

def stats(path):
    t = table(path, ack=False)
    g = t.getcol("CPARAM"); f = t.getcol("FLAG"); t.close()
    a = np.abs(g)[~f]
    return (np.median(a) if a.size else np.nan, f.mean(), np.percentile(a, 10) if a.size else np.nan,
            np.percentile(a, 90) if a.size else np.nan)

print("ch  MHz    3C444_med  p10   p90  flag | 3C444_att14 | CenA_med  p10   p90  flag | ratio 3C444/CenA")
for p in sorted(glob.glob(f"{R3}/calibrator_1132988648_ch_*.bcal"), key=lambda s: int(re.findall(r"_ch_(\d+)\.bcal", s)[0])):
    ch = int(re.findall(r"_ch_(\d+)\.bcal", p)[0])
    s3 = stats(p)
    sa = stats(p + ".att14.0") if os.path.exists(p + ".att14.0") else (np.nan,) * 4
    lo = ch if ch % 2 == 0 or True else ch
    cand = glob.glob(f"{P}/qs2_1132976944_ch*-*/*/calibrators/caltables/calibrator_*_ch_{ch}.bcal")
    sc = stats(cand[0]) if cand else (np.nan,) * 4
    print(f"{ch:3d} {ch*1.28:6.2f}  {s3[0]:8.4f} {s3[2]:6.3f} {s3[3]:6.3f} {s3[1]:.2f} | {sa[0]:8.4f}    | "
          f"{sc[0]:8.4f} {sc[2]:6.3f} {sc[3]:6.3f} {sc[1]:.2f} | {s3[0]/sc[0]:.3f}  {os.path.basename(cand[0]) if cand else '-'}")
