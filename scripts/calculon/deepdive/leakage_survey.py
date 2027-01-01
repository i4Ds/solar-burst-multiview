"""Survey of the leakage (D) tables of all P-AIRCARS runs on calculon. Reads only; writes OUT/survey.json.

Per channel with a table: the table as a 4x4 matrix (Stokes in -> Stokes out, mean over all baselines of
D_p^-1 B D_q^-H), so how much it changes I and how much I it puts into V, and V into I.
Per channel with final maps (with or without a table): flux within 2 R_sun (all, and quiet disk = map clipped at the
95th percentile), and Q, U, V over I at the brightest point, for up to 40 frames common to the run's channels.

    python leakage_survey.py <OUT>
"""
import glob, json, os, re, sys
from multiprocessing import Pool
import numpy as np
import zarr
from astropy.io import fits

OUT = sys.argv[1]
ROOT = "/scratch/andre_csillaghy/paircars/out"
NCPU = int(os.environ.get("SLURM_CPUS_PER_TASK", 4))
NFRAMES = 40
# Stokes <-> (XX, XY, YX, YY) as wsclean: XX = I+Q, YY = I-Q, XY = U+iV, YX = U-iV
S2C = np.array([[1, 1, 0, 0], [0, 0, 1, 1j], [0, 0, 1, -1j], [1, -1, 0, 0]])
C2S = np.linalg.inv(S2C)


def table(path):
    gs = glob.glob(f"{path}/D/D_*/gains")
    if not gs:
        return dict(error="no gains")
    Ms, amp, conv = [], [], []
    for g in gs:
        a = zarr.open(g, mode="r")[...][:, :, :, 0, :]
        fl = zarr.open(os.path.dirname(g) + "/gain_flags", mode="r")[...][..., 0].astype(bool)
        conv.append(float(np.mean(zarr.open(os.path.dirname(g) + "/conv_perc", mode="r")[...])))
        for t in range(a.shape[0]):
            for c in range(a.shape[1]):
                ok = ~fl[t, c] & np.isfinite(a[t, c]).all(-1)
                D = a[t, c][ok].reshape(-1, 2, 2)
                if len(D) < 20 or np.allclose(D, 0):
                    continue
                ok = np.abs(np.linalg.det(D)) > 1e-3
                J = np.linalg.inv(D[ok]); n = len(J)
                # mean over pairs p != q of J_p (x) conj(J_q)
                s = J.sum(0)
                K = (np.einsum("ij,kl->ikjl", s, s.conj()) - np.einsum("pij,pkl->ikjl", J, J.conj())).reshape(4, 4) / (n * (n - 1))
                Ms.append((C2S @ K @ S2C).real); amp.append(np.median(np.abs(D), 0).ravel())
    if not Ms:
        return dict(error="all flagged")
    return dict(M=np.mean(Ms, 0).tolist(), amp=np.mean(amp, 0).tolist(), nsol=len(Ms), conv=float(np.mean(conv)), mtime=os.path.getmtime(path))


def leakfile(path):
    try:
        f, d = np.load(path, allow_pickle=True)
        return dict(mhz=float(f), rounds={int(k): [float(np.ravel(x)[0]) for x in v] for k, v in d.items()})
    except Exception as e:
        return dict(error=repr(e))


def one_map(f):
    try:
        with fits.open(f) as hd:
            d = np.nan_to_num(np.squeeze(hd[0].data).astype(float)); h = hd[0].header
        if d.ndim != 3 or d.shape[0] != 4:
            return None
        u = 3600. if h.get("CUNIT1", "arcsec").strip() == "deg" else 1.
        y, x = np.mgrid[:d.shape[1], :d.shape[2]]
        x = ((x - h["CRPIX1"] + 1) * h["CDELT1"] + h["CRVAL1"]) * u; y = ((y - h["CRPIX2"] + 1) * h["CDELT2"] + h["CRVAL2"]) * u
        m = np.hypot(x, y) < 2 * h.get("RSUN_OBS", 960.)
        bu = 3600. if max(h["BMAJ"], 0) < 5 else 1.          # beam in degrees
        b = np.pi * h["BMAJ"] * h["BMIN"] * bu ** 2 / (4 * np.log(2)) / abs(h["CDELT1"] * h["CDELT2"] * u ** 2)
        I = d[0]; lev = np.percentile(I[m & (I > 0)], 95)
        k = np.unravel_index(np.argmax(np.where(m, I, -np.inf)), I.shape)
        return dict(total=I[m].sum() / b, quiet=np.clip(I, None, lev)[m].sum() / b, peak=I[k], level=lev, x=x[k], y=y[k],
                    srcQ=d[1][k] / I[k], srcU=d[2][k] / I[k], srcV=d[3][k] / I[k],
                    Q=d[1][m].sum() / b, U=d[2][m].sum() / b, V=d[3][m].sum() / b, unit=h.get("BUNIT", ""))
    except Exception as e:
        return dict(error=repr(e), file=f)


def run(t):
    tag = t.split("/")[-3]; r = dict(tag=tag, target=t, channels={}, maps={})
    for p in glob.glob(f"{t}/caltables/*.[bg]cal") + glob.glob(f"{t}/caltables/*.dcal"):
        m = re.search(r"_ch_(\d+)\.(\w+)$", p)
        if m:
            r["channels"].setdefault(m[1], {}).setdefault("tables", []).append(m[2])
    for c, v in r["channels"].items():
        for p in glob.glob(f"{t}/caltables/*_ch_{c}.dcal"):
            v["D"] = table(p)
        for p in glob.glob(f"{t}/caltables/*_ch_{c}.leakage"):
            v["leak"] = leakfile(p)
    best = max((sorted(glob.glob(f"{d}/final_hpcs/*IQUV*HPC.fits")) for d in glob.glob(f"{t}/imagedir*")), key=len, default=[])
    by = {}
    for f in best:
        m = re.search(r"time_([\d.]+)_freq_([\d.]+)_", f)
        if m:
            by.setdefault(m[2], {})[m[1]] = f
    if by:
        common = sorted(set.intersection(*(set(v) for v in by.values())))
        r["ncommon"] = len(common)
        pick = [common[i] for i in np.unique(np.linspace(0, len(common) - 1, min(NFRAMES, len(common))).astype(int))] if common else []
        r["times"] = pick
        for f, v in by.items():
            r["maps"][f] = [one_map(v[k]) for k in pick]
    return r


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    T = sorted(t for t in glob.glob(f"{ROOT}/*/*/*_target") if os.path.isdir(t))
    print(len(T), "runs", flush=True); res = []
    with Pool(NCPU) as p:
        for i, r in enumerate(p.imap_unordered(run, T)):
            res.append(r)
            if i % 50 == 0:
                print(i, r["tag"], flush=True)
    json.dump(res, open(f"{OUT}/survey.json", "w"), default=float)
    print("SURVEY_DONE", len(res), "runs,", sum("D" in c for r in res for c in r["channels"].values()), "leakage tables,",
          sum(bool(r["maps"]) for r in res), "runs with maps")
