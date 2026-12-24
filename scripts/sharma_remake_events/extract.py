"""Reduce our remake cubes to what the time-frequency search needs (paper Fig. 10, §6.3).

Per band: σ_map per frame (robust std off the Sun), frame mask (median + 5 MAD jump cut, as
bursts.detect), and the cube max-pooled over 5x5 pixels (250"x250" cells) as T_B and as T_B/σ_map.
Time axis = frame index x 0.5 s, the six scans joined, as the paper's Fig. 10.
    python extract.py CUBE_DIR OUT.npz
"""
import sys
import numpy as np
from solarburst.maps import load_sub_cube

BANDS = [("084-085", 108), ("093-094", 120), ("103-104", 133), ("113-114", 145),
         ("139-140", 179), ("153-154", 197), ("169-170", 217), ("187-188", 240)]
P = 5
out = {"mhz": np.array([m for _, m in BANDS])}
for ch, mhz in BANDS:
    s = load_sub_cube(f"{sys.argv[1]}/Tb_20151203_{ch}_ours.npz"); c = s["cube"]
    nt = len(c); obs = np.asarray(s["obsid"]) if "obsid" in s else None
    y, x = np.mgrid[:200, :200]; r = np.hypot(x - 99.5, y - 99.5) * 50; off = r > 1800
    sig = np.array([1.4826 * np.nanmedian(np.abs(f[off] - np.nanmedian(f[off]))) if np.isfinite(f[off]).any() else np.nan for f in c])
    ok = np.isfinite(sig) & (sig > 1); med = np.median(sig[ok]); mad = 1.4826 * np.median(np.abs(sig[ok] - med))
    ok &= sig < med + 5 * mad
    pool = np.nan_to_num(c, nan=-np.inf).reshape(nt, 200 // P, P, 200 // P, P).max(axis=(2, 4))
    pool[~ok] = np.nan; pool[~np.isfinite(pool)] = np.nan
    out[f"tb_{mhz}"] = pool.astype(np.float32)
    out[f"sig_{mhz}"] = sig.astype(np.float32); out[f"ok_{mhz}"] = ok
    out["rsun"] = s["rsun_arcsec"]; out[f"times_{mhz}"] = np.asarray(s["times"])
    if obs is not None: out[f"obsid_{mhz}"] = obs
    print(mhz, nt, int(ok.sum()), round(float(med), 1), flush=True)
    del c, s, pool
np.savez(sys.argv[2], **out)
