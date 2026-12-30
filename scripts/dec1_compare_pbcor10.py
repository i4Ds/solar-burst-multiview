"""Compare two sets of 10 s full-Stokes P-AIRCARS pbcor maps of 1 Dec 2015, frame by frame.

usage: python scripts/dec1_compare_pbcor10.py THEIRS_DIR OUT_DIR OURS_DIR [OURS_DIR ...]

Frames are matched by frequency and nearest start time (within 6 s). When several
OURS_DIRs hold the same frequency, the last one wins (put reruns last).
rms is measured more than 2200" from the image centre (off the Sun).
Writes summary.{png,svg}, ratio_time.png, mean_{I,Q,U,V}.png and rows.json.
"""
import glob, json, re, sys
from datetime import datetime
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from astropy.io import fits

A, out, Bs = sys.argv[1], sys.argv[2], sys.argv[3:]
STAMP = datetime.now().strftime("made %Y-%m-%d")


def key(f):
    m = re.search(r"time_(\d{14}\.\d)_freq_([\d.]+)_", f)
    return datetime.strptime(m.group(1), "%Y%m%d%H%M%S.%f"), float(m.group(2))


def index(dirs):
    r = {}
    for d in dirs:
        here = {}
        for f in glob.glob(d + "/**/*_pbcor.fits", recursive=True):
            t, fr = key(f)
            here.setdefault(fr, []).append((t, f))
        r.update(here)  # later dirs replace whole frequencies
    return {k: sorted(v) for k, v in r.items()}


ia, ib = index([A]), index(Bs)
F = sorted(set(ia) & set(ib))
print("frequencies in both", len(F), "only theirs", sorted(set(ia) - set(ib)), "only ours", sorted(set(ib) - set(ia)))
rows, means = [], {}
for fr in F:
    sa = sb = None
    n = 0
    for t, fa in ia[fr]:
        tb, fb = min(ib[fr], key=lambda x: abs((x[0] - t).total_seconds()))
        if abs((tb - t).total_seconds()) > 6:
            continue
        ha, hb = fits.open(fa)[0], fits.open(fb)[0]
        a, b = np.squeeze(ha.data).astype(float), np.squeeze(hb.data).astype(float)
        if a.shape != b.shape:
            print("shape differs", fa, a.shape, b.shape)
            continue
        npx = a.shape[-1]
        yy, xx = np.mgrid[:npx, :npx]
        off = np.hypot(xx - npx / 2, yy - npx / 2) * abs(ha.header["CDELT1"]) * 3600 > 2200
        rows.append(dict(f=fr, t=t.isoformat(), tb=tb.isoformat(),
                         peak_a=float(np.nanmax(a[0])), peak_b=float(np.nanmax(b[0])),
                         flux_a=float(np.nansum(np.where(off, 0, a[0]))), flux_b=float(np.nansum(np.where(off, 0, b[0]))),
                         bmaj_a=ha.header.get("BMAJ", np.nan) * 60, bmaj_b=hb.header.get("BMAJ", np.nan) * 60,
                         **{f"rms{s}_{w}": float(np.nanstd(m[i][off])) for i, s in enumerate("IQUV") for w, m in (("a", a), ("b", b))}))
        sa = a if sa is None else sa + a
        sb = b if sb is None else sb + b
        n += 1
    if n:
        means[fr] = (sa / n, sb / n, n)
json.dump(rows, open(out + "/rows.json", "w"), indent=0)
print(len(rows), "matched frames")


def agg(fn):
    m, lo, hi = [], [], []
    for fr in F:
        v = [fn(r) for r in rows if r["f"] == fr]
        m.append(np.median(v) if v else np.nan)
        lo.append(min(v) if v else np.nan)
        hi.append(max(v) if v else np.nan)
    return np.array(m), np.array(lo), np.array(hi)


# 1. summary against frequency
panels = [("Stokes I peak (Jy/beam)", lambda r: r["peak_a"], lambda r: r["peak_b"]),
          ("Ratio theirs / ours", None, None),
          ("Dynamic range (I peak / I rms off the Sun)", lambda r: r["peak_a"] / r["rmsI_a"], lambda r: r["peak_b"] / r["rmsI_b"]),
          ("Q, U, V rms off the Sun, mean of three (Jy/beam)", lambda r: np.mean([r[f"rms{s}_a"] for s in "QUV"]),
           lambda r: np.mean([r[f"rms{s}_b"] for s in "QUV"]))]
fig, ax = plt.subplots(1, 4, figsize=(20, 4.8), constrained_layout=True)
for a_, (lab, fa_, fb_) in zip(ax, panels):
    if fa_ is None:
        for fn, c, nm in ((lambda r: r["peak_a"] / r["peak_b"], "k", "I peak"),
                          (lambda r: r["flux_a"] / r["flux_b"], "C2", "I summed over the Sun (r < 2200″)"),
                          (lambda r: np.mean([r[f"rms{s}_a"] for s in "QUV"]) / np.mean([r[f"rms{s}_b"] for s in "QUV"]), "C1", "Q, U, V rms")):
            m, lo, hi = agg(fn)
            a_.fill_between(F, lo, hi, color=c, alpha=.15)
            a_.plot(F, m, "o-", color=c, ms=4, label=nm)
        a_.axhline(1, color="grey", lw=.8)
        a_.set_ylim(0, 2)
    else:
        for fn, c, nm in ((fa_, "C3", "theirs"), (fb_, "C0", "ours (Cen A)")):
            m, lo, hi = agg(fn)
            a_.fill_between(F, lo, hi, color=c, alpha=.2)
            a_.plot(F, m, "o-", color=c, ms=4, label=nm)
        a_.set_ylim(0, None)
    a_.set_title(lab, fontsize=10)
    a_.set_xlabel("Frequency (MHz)")
    a_.grid(alpha=.3)
    a_.legend(fontsize=8)
fig.suptitle("1 December 2015, all matched 10 s frames (line: median, band: range over frames). " + STAMP, fontsize=10)
for ext in ("png", "svg"):
    fig.savefig(f"{out}/summary.{ext}", dpi=90)
plt.close(fig)

# 2. I peak ratio against time, one line per frequency
fig, a_ = plt.subplots(figsize=(10, 4.6), constrained_layout=True)
cm = plt.get_cmap("viridis")
for k, fr in enumerate(F):
    rr = [r for r in rows if r["f"] == fr]
    t = [datetime.fromisoformat(r["t"]) for r in rr]
    a_.plot(t, [r["peak_a"] / r["peak_b"] for r in rr], "-", color=cm(k / (len(F) - 1)), lw=1)
sm = matplotlib.cm.ScalarMappable(cmap=cm, norm=matplotlib.colors.Normalize(F[0], F[-1]))
fig.colorbar(sm, ax=a_).set_label("Frequency (MHz)")
a_.axhline(1, color="grey", lw=.8)
a_.set_ylabel("Stokes I peak, theirs / ours")
a_.set_xlabel("Start of the 10 s frame (UT, 1 Dec 2015)")
a_.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%H:%M:%S"))
a_.grid(alpha=.3)
a_.set_title("Ratio of the Stokes I peaks in every frame. " + STAMP, fontsize=10)
fig.savefig(f"{out}/ratio_time.png", dpi=90)
plt.close(fig)

# 3. mean maps per Stokes: rows theirs / ours / difference, two blocks of 12 channels
for s, nm in enumerate("IQUV"):
    fig, ax = plt.subplots(6, 12, figsize=(17, 9.8),
                           gridspec_kw=dict(wspace=.04, hspace=.22, left=.05, right=.92, top=.92, bottom=.01))
    for a_ in ax.flat:
        a_.axis("off")
    for k, fr in enumerate(F):
        if fr not in means:
            continue
        ma, mb, n = means[fr]
        ipk = np.nanmax(mb[0])
        c0, r0 = k % 12, 3 * (k // 12)
        for r, (M, lab) in enumerate(((ma[s], "theirs"), (mb[s], "ours"), (ma[s] - mb[s], "theirs − ours"))):
            a_ = ax[r0 + r, c0]
            a_.axis("on")
            a_.set_xticks([])
            a_.set_yticks([])
            if s == 0 and r < 2:
                im0 = a_.imshow(M / ipk * 100, origin="lower", cmap="jet", vmin=0, vmax=100)
            else:
                im1 = a_.imshow(M / ipk * 100, origin="lower", cmap="coolwarm", vmin=-5, vmax=5)
            c = M.shape[-1] // 2
            a_.set_xlim(c - 80, c + 80)
            a_.set_ylim(c - 80, c + 80)
            if r == 0:
                a_.set_title(f"{fr:.2f} MHz", fontsize=8)
            if c0 == 0:
                a_.set_ylabel(lab, fontsize=9)
    cax = fig.add_axes([.935, .1, .012, .35])
    fig.colorbar(im1, cax=cax).set_label("% of our I peak", fontsize=9)
    if s == 0:
        cax2 = fig.add_axes([.935, .55, .012, .35])
        fig.colorbar(im0, cax=cax2).set_label("I, % of our I peak", fontsize=9)
    fig.suptitle(f"1 December 2015, Stokes {nm}, mean of the matched 10 s frames. Rows: theirs, ours, theirs − ours, "
                 f"in % of our Stokes I peak per channel (±5 % where signed). {STAMP}", fontsize=10)
    fig.savefig(f"{out}/mean_{nm}.png", dpi=75)
    plt.close(fig)
