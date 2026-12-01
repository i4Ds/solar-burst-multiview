#!/usr/bin/env python3
"""One comparison figure per observation: CASA, P-AIRCARS, Rapthor and AIA 193 Å.

    python scripts/qs_compare.py OBSID [OBSID ...]

Reads data/qs/<obsid>/ (scripts/qs_pull.py). Rows are the coarse-channel pairs
that have at least one radio map; columns CASA (Mohan mean, rotated by the
P-angle), P-AIRCARS (self-calibrated, Rayleigh–Jeans), Rapthor (last round,
first channel of the pair, resampled to helioprojective, Rayleigh–Jeans) and AIA
193 Å nearest mid-scan with the CASA (or else P-AIRCARS) 50 % (dashed) and 80 %
contours. Each radio panel has its own colour scale. Writes compare.png and
compare.json (peaks in MK, column ratios) next to the products. No obsid appears
in this code.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import sunpy.visualization.colormaps  # noqa: E402,F401
from astropy.io import fits  # noqa: E402
from matplotlib.colors import PowerNorm  # noqa: E402
from matplotlib.patches import Circle  # noqa: E402
from scipy.ndimage import rotate  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "src"))
from quiet_paircars_aia import ensure_aia193  # noqa: E402
from solarburst.maps import aia_hpc_cutout, radec_to_hpc  # noqa: E402

DATA = REPO / "data" / "qs"
FOV, AIA_FOV, CUT = 2500.0, 1400.0, 0.12


def rj(jy, mhz, bmaj, bmin):
    lam = 299792458.0 / (mhz * 1e6)
    om = math.pi * math.radians(bmaj / 3600) * math.radians(bmin / 3600) / (4 * math.log(2))
    return jy * 1e-26 * lam ** 2 / (2 * 1.380649e-23 * om)


def casa_map(d, pair, pang):
    f = d / "casa" / pair / "mean_tb.npz"
    if not f.exists():
        return None
    z = np.load(f)
    tb = rotate(np.nan_to_num(z["tb"] / 1e6), pang, reshape=False, order=1, cval=0.0)
    return tb, list(z["extent"])


def pc_map(d, pair, mhz):
    fs_ = sorted((d / "paircars").glob(f"*_{d.name}_ch{pair}_qs.npz"))
    if not fs_:
        return None
    z = np.load(fs_[-1])
    j = int(np.argmin(np.abs(z["freqs"] - mhz)))
    b = z["beams"][j]
    return rj(np.nanmean(z["data"][:, j], axis=0), float(z["freqs"][j]), b[0], b[1]) / 1e6, list(z["extent"])


def rapthor_map(d, pair):
    a = int(pair.split("-")[0])
    fs_ = sorted((d / "rapthor" / f"ch{a}").glob("*.fits*"))
    if not fs_:
        return None
    with fits.open(fs_[-1]) as h:
        hdu = h[1] if len(h) > 1 and h[0].data is None else h[0]
        data, hd = np.squeeze(hdu.data).astype(float), hdu.header
    data = data[0] if data.ndim == 3 else data
    img, ext = radec_to_hpc(data, hd, fov_arcsec=FOV)
    mhz = float(hd.get("CRVAL3", 1.28e6 * a)) / 1e6
    return rj(img, mhz, hd["BMAJ"] * 3600, hd["BMIN"] * 3600) / 1e6, ext


def radio(ax, m, rsun):
    tb, ext = m
    pk = float(np.nanmax(tb))
    im = ax.imshow(np.where(tb > CUT * pk, tb, np.nan), origin="lower", extent=ext, cmap="jet", vmin=0, vmax=pk)
    ax.contour(tb, levels=[0.5 * pk, 0.8 * pk], extent=ext, origin="lower", colors="black", linewidths=0.7)
    for r in (1, 2):
        ax.add_patch(Circle((0, 0), r * rsun, fill=False, color="brown", lw=1.0))
    ax.set_xlim(-FOV, FOV)
    ax.set_ylim(-FOV, FOV)
    ax.set_aspect("equal")
    ax.text(0.03, 0.97, f"{pk:.2f} MK", transform=ax.transAxes, va="top", color="white",
            bbox=dict(boxstyle="round,pad=0.15", fc="black", alpha=0.5, lw=0))
    return im, pk


def one(obsid: str) -> None:
    d = DATA / obsid
    dv = json.loads((d / "derive.json").read_text())
    pang, rsun = dv["sun"]["p_angle_deg"], dv["sun"]["radius_arcsec"]
    pairs = sorted(dv["pairs"], key=lambda p: int(p.split("-")[0]))
    rows = []
    for p in pairs:
        mhz = 1.28 * sum(int(x) for x in p.split("-")) / 2
        maps = {"CASA": casa_map(d, p, pang), "P-AIRCARS": pc_map(d, p, mhz), "Rapthor": rapthor_map(d, p)}
        if any(maps.values()):
            rows.append((p, mhz, maps))
    if not rows:
        print(f"{obsid}: no maps yet")
        return
    aia_path = ensure_aia193(dv["mid"][:19])
    aia, aia_ext = aia_hpc_cutout(aia_path, fov_arcsec=AIA_FOV)
    pos = aia[np.isfinite(aia) & (aia > 0)]
    lo, hi = np.percentile(pos, [1, 99.7])
    cols = ["CASA", "P-AIRCARS", "Rapthor"]
    fig, axes = plt.subplots(len(rows), 4, figsize=(15, 3.7 * len(rows) + 0.8), constrained_layout=True, squeeze=False)
    peaks = {}
    for i, (p, mhz, maps) in enumerate(rows):
        peaks[p] = {"mhz": round(mhz, 2)}
        for j, c in enumerate(cols):
            ax = axes[i, j]
            if maps[c] is None:
                ax.axis("off")
                ax.text(0.5, 0.5, "no map", ha="center", transform=ax.transAxes, color="0.5")
                continue
            im, pk = radio(ax, maps[c], rsun)
            fig.colorbar(im, ax=ax, fraction=0.046, pad=0.02, label="MK")
            peaks[p][c] = round(pk, 3)
            if i == 0:
                ax.set_title(c)
        ref = maps["CASA"] or maps["P-AIRCARS"] or maps["Rapthor"]
        ax = axes[i, 3]
        ax.imshow(np.clip(aia, lo, hi), origin="lower", extent=aia_ext, cmap="sdoaia193", norm=PowerNorm(0.35, lo, hi))
        pk = np.nanmax(ref[0])
        ax.contour(ref[0], levels=[0.5 * pk], extent=ref[1], origin="lower", colors="white", linestyles="dashed")
        ax.contour(ref[0], levels=[0.8 * pk], extent=ref[1], origin="lower", colors="cyan")
        ax.set_xlim(-AIA_FOV, AIA_FOV)
        ax.set_ylim(-AIA_FOV, AIA_FOV)
        ax.set_aspect("equal")
        if i == 0:
            ax.set_title("AIA 193 Å, radio contours")
        axes[i, 0].set_ylabel(f"{mhz:.1f} MHz\nSolar Y (″)")
        for a, b in (("CASA", "P-AIRCARS"), ("Rapthor", "P-AIRCARS"), ("CASA", "Rapthor")):
            if a in peaks[p] and b in peaks[p]:
                peaks[p][f"{a}/{b}"] = round(peaks[p][a] / peaks[p][b], 2)
    t = aia_path.stem
    fig.suptitle(f"{dv['mid'][:10]}, mid-scan {dv['mid'][11:16]} UT. CASA rotated by {pang:+.1f}° (P-angle). "
                 f"AIA 193 Å at {t[16:18]}:{t[18:20]}:{t[20:22]} UT. Each panel on its own scale; "
                 "contours at 50 % (dashed) and 80 %.", x=0.01, ha="left")
    fig.savefig(d / "compare.png", dpi=110)
    plt.close(fig)
    (d / "compare.json").write_text(json.dumps({"aia": t, "peaks": peaks}, indent=1))
    print(f"{obsid}: compare.png, {len(rows)} bands")


def main() -> int:
    ids = sys.argv[1:] or [p.name for p in DATA.iterdir() if (p / "derive.json").exists()]
    for o in ids:
        one(o)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
