"""Count maps (Fig. 7A) for all 8 bands, full data: three readings of §4.3 criterion 2 next to the paper.

Rows: ours (>5σ_map and >6σ_time), 6σ_map only, 6σ_map only on the negated cube (noise only),
paper Fig. 7A. Writes PNG + JSON of disc / off-Sun pixel-event counts.
    python dd_allbands.py CUBE_DIR PAPER_DIR OUT_PREFIX
"""
import json, sys
import numpy as np, matplotlib; matplotlib.use('agg'); import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm
from matplotlib.patches import Circle
from solarburst.maps import load_sub_cube
from solarburst.bursts import _filter_psf, _n_runs, pixels_per_beam, mad_std

CUBES, PAPER, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
BANDS = [("084-085", 108), ("093-094", 120), ("103-104", 133), ("113-114", 145),
         ("139-140", 179), ("153-154", 197), ("169-170", 217), ("187-188", 240)]
NAMES = ["ours: >5σ_map and >6σ_time", "6σ_map only", "6σ_map only, cube × −1 (noise)"]
pap = plt.imread(f"{PAPER}/fig7.jpeg")
fig, ax = plt.subplots(4, 8, figsize=(26, 13.5))
stats = {}
for i, (ch, mhz) in enumerate(BANDS):
    s = load_sub_cube(f"{CUBES}/Tb_20151203_{ch}_ours.npz"); c = s["cube"]
    y, x = np.mgrid[:200, :200]; r = np.hypot(x - 99.5, y - 99.5) * 50
    off = r > 1800; disc = r < s["rsun_arcsec"]
    sig = np.array([1.4826 * np.nanmedian(np.abs(f[off] - np.nanmedian(f[off]))) for f in c])
    ok = np.isfinite(sig) & (sig > 1); med = np.median(sig[ok]); mad = 1.4826 * np.median(np.abs(sig[ok] - med))
    ok &= sig < med + 5 * mad
    d = np.nan_to_num(c[ok]); del c, s["cube"]
    sm = sig[ok][:, None, None]; npb = pixels_per_beam(s["bmaj_deg"], s["bmin_deg"], 50.0)
    st = mad_std(d, axis=0)[None]
    st_band = {"frames": int(ok.sum()), "of": int(len(ok)), "sigma_map_K": float(np.median(sig[ok])),
               "beam_arcmin": [round(s["bmaj_deg"] * 60, 2), round(s["bmin_deg"] * 60, 2)]}
    for k, (name, dd, thr) in enumerate(((NAMES[0], d, np.maximum(5 * sm, 6 * st)),
                                         (NAMES[1], d, np.broadcast_to(6 * sm, d.shape)), (NAMES[2], -d, np.broadcast_to(6 * sm, d.shape)))):
        det = _filter_psf((dd > thr) & (dd > 0), dd, thr, npb); n = _n_runs(det).astype(float)
        st_band[name] = {"disc": int(n[disc].sum()), "off": int(n[off].sum())}
        a = ax[k, i]
        im = a.imshow(np.ma.masked_less_equal(n, 0), origin="lower", extent=[-5000, 5000, -5000, 5000],
                      cmap="YlOrBr", norm=LogNorm(1, 100), interpolation="nearest")
        a.add_patch(Circle((0, 0), s["rsun_arcsec"], fill=False, color="k", lw=.8))
        a.set_xlim(-2500, 2500); a.set_ylim(-2500, 2500); a.tick_params(labelsize=6)
        a.set_title(f"{mhz} MHz, {name}\n{int(n[disc].sum())} on disc", fontsize=8)
    del d
    cc, rr = i % 4, i // 4
    x0, y0, x1, y1 = 185 + cc * 452, 5 + rr * 413, 579 + cc * 452, 400 + rr * 413
    ax[3, i].imshow(pap[y0:y1, x0:x1]); ax[3, i].set_axis_off()
    ax[3, i].set_title(f"Sharma et al. 2022 Fig. 7A, {mhz} MHz", fontsize=8)
    stats[mhz] = st_band; print(mhz, json.dumps(st_band), flush=True)
fig.colorbar(im, ax=ax[:3, :], shrink=.5, label="events per pixel (not scaled per beam)")
fig.suptitle("Count maps (§4.3, Fig. 7A), all 8 bands, all scans (197 MHz: 5 of 6): three readings of criterion 2 vs the paper", fontsize=12)
fig.savefig(f"{OUT}.png", dpi=70, bbox_inches="tight")
json.dump(stats, open(f"{OUT}.json", "w"), indent=1)
