"""All leakage (D) gains of leakage_survey.py and the tile positions, in one file: OUT/gains.npz (reads only)."""
import glob, os, re, sys
import numpy as np, zarr
from astropy.io import fits
OUT = sys.argv[1]; P = "/scratch/andre_csillaghy/paircars"; d = {}
for p in sorted(glob.glob(f"{P}/out/*/*/*_target/caltables/*.dcal")):
    g = glob.glob(f"{p}/D/D_*/gains")
    if not g: continue
    a = np.concatenate([zarr.open(x, mode="r")[...][:, :, :, 0] for x in g], 1)
    f = np.concatenate([zarr.open(os.path.dirname(x) + "/gain_flags", mode="r")[...][..., 0] for x in g], 1)
    a[f.astype(bool)] = np.nan
    tag = p.split("/")[-5]; c = re.search(r"_ch_(\d+)\.dcal", p)[1]
    d[f"{tag}|{c}"] = np.nanmean(a, 0).astype("complex64")
obs = {m[1] for m in (re.search(r"(1[0-9]{9})", k) for k in d) if m}
mf = {}
for root in (f"{P}/meta", f"{P}/data", "/scratch/andre_csillaghy/qs", f"{P}/work"):
    for depth in ("*", "*/*", "*/*/*"):
        for f in glob.glob(f"{root}/{depth}.metafits"):
            o = re.search(r"(1[0-9]{9})", os.path.basename(f))
            if o and o[1] in obs: mf.setdefault(o[1], f)
for o, f in mf.items():
    t = fits.getdata(f, 1); i = np.unique(t["Antenna"], return_index=True)[1]
    d[f"pos|{o}"] = np.c_[t["East"][i], t["North"][i], t["Height"][i]]
print("tables", sum("|" in k and not k.startswith("pos") for k in d), "positions", len(mf), "missing", sorted(obs - set(mf)))
from casacore.tables import table
for m in glob.glob(f"{P}/walkthrough/1093148224_ch169-170/target_*_ch_169_*_basiccal_nopol.ms")[:1]:
    t = table(m + "/ANTENNA", ack=False); d["msname"] = np.array(t.getcol("NAME")); d["mspos"] = t.getcol("POSITION")
np.savez_compressed(f"{OUT}/gains.npz", **d); print("DUMP_DONE")
