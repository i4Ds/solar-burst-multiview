"""10 s frames test (31 Dec 2026): 18 Dec 2024, 88.24 MHz, the production run (13 frames,
P-AIRCARS as installed) against the same pair with the exact-frames patch
(PAIRCARS_EXACT_FRAMES=1, 38ae5f83f). Row 1: frame start times and steps. Rows 2-3: the
frames in Stokes I, jet 0-1.6 MK, every map at the same scale.
python scripts/frames10_fig.py OLD.npz NEW.npz OUT_STEM"""
import sys, math, datetime
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle

plt.rcParams.update({"svg.fonttype": "none", "font.size": 8})
old, new, stem = np.load(sys.argv[1]), np.load(sys.argv[2]), sys.argv[3]


def secs(z):
    t = [datetime.datetime.strptime(str(x)[:14], "%Y%m%d%H%M%S").timestamp() + float("0" + str(x)[14:]) for x in z["times"]]
    return np.array(t)


def tb(z, k):
    b = z["beams"][0]; mhz = float(z["freqs"][0])
    lam = 299792458.0 / (mhz * 1e6)
    om = math.pi * math.radians(b[0] / 3600) * math.radians(b[1] / 3600) / (4 * math.log(2))
    return z["data"][k, 0] * 1e-26 * lam ** 2 / (2 * 1.380649e-23 * om) / 1e6


t0 = min(secs(old)[0], secs(new)[0])
fig = plt.figure(figsize=(16, 9.2))
gs = fig.add_gridspec(3, 16, height_ratios=[0.9, 1, 1], hspace=0.35, wspace=0.08)
ax = fig.add_subplot(gs[0, :8])
for z, lab, c in ((old, "production run (as installed)", "#c8423b"), (new, "with the exact-frames patch", "#2b6cb0")):
    s = secs(z) - t0
    ax.plot(s, np.zeros_like(s) + (1 if z is old else 0), "|", ms=18, mew=2, color=c, label=f"{lab}: {len(s)} frames")
ax.set_yticks([0, 1]); ax.set_yticklabels(["patch", "production"]); ax.set_ylim(-0.6, 1.6)
ax.set_xlabel("frame time stamp, seconds after the first one"); ax.legend(loc="upper right", fontsize=7, frameon=False)
ax.set_title("Frame time stamps (centre of each frame's first 2 s bin)", loc="left")
ax2 = fig.add_subplot(gs[0, 9:])
for z, c, lab in ((old, "#c8423b", "production"), (new, "#2b6cb0", "patch")):
    d = np.diff(secs(z))
    ax2.plot(range(1, len(d) + 1), d, "o-", color=c, label=f"{lab}: steps {d.min():.1f}-{d.max():.1f} s")
ax2.axhspan(9.5, 10.5, color="#4a9a4a", alpha=0.15, label="test I13: 10 s ± 0.5 s")
ax2.set_xlabel("step number"); ax2.set_ylabel("step between frames (s)"); ax2.set_ylim(8, 15)
ax2.legend(fontsize=7, frameon=False); ax2.set_title("Steps between frames", loc="left")
ext = list(new["extent"])
for row, z, lab in ((1, old, "production"), (2, new, "patch")):
    for k in range(16):
        a = fig.add_subplot(gs[row, k])
        a.set_xticks([]); a.set_yticks([])
        if k >= len(z["times"]):
            a.axis("off"); continue
        im = a.imshow(tb(z, k), origin="lower", extent=list(z["extent"]), cmap="jet", vmin=0, vmax=1.6)
        a.add_patch(Circle((0, 0), 960, fill=False, color="w", lw=0.6))
        a.set_xlim(-1900, 1900); a.set_ylim(-1900, 1900)
        a.set_title(str(z["times"][k])[8:10] + ":" + str(z["times"][k])[10:12] + ":" + str(z["times"][k])[12:16], fontsize=6.5)
        if k == 0:
            a.set_ylabel(f"{lab}\n({len(z['times'])} frames)", fontsize=8)
cb = fig.colorbar(im, ax=fig.axes[-16:], fraction=0.01, pad=0.005); cb.set_label("Stokes I T_B (MK)")
fig.suptitle("18 Dec 2024, 88.24 MHz: frames of P-AIRCARS as installed (12–14 s) and with the exact-frames patch (10 s)",
             x=0.01, ha="left", fontsize=11)
fig.text(0.01, 0.01, f"Made {datetime.date.today():%d %b %Y}. Patch run: calculon qs-cmp/frames10, tag f10c, P-AIRCARS 38ae5f83f on 9c7890c5c, "
         "PAIRCARS_EXACT_FRAMES=1 and PAIRCARS_MATCH_ANT_NAMES=1. Circle: 1 solar radius. Same Sun data, calibrator and "
         "time range; interference flagging off in both runs.", fontsize=7, color="#555")
for e in ("svg", "png"):
    fig.savefig(f"{stem}.{e}", dpi=110)
print("written", stem)
