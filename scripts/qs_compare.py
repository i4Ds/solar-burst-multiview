#!/usr/bin/env python3
"""One figure per observation: every P-AIRCARS channel over AIA 193 Å.

    python scripts/qs_compare.py OBSID [OBSID ...]

Reads data/qs/<obsid>/ (scripts/qs_pull.py). One panel per coarse channel: AIA
193 Å nearest mid-scan, with the 50 % (dashed) and 80 % contours of the
P-AIRCARS Stokes I map (mean of the 10 s maps, Rayleigh–Jeans, primary-beam
corrected, helioprojective). The panel title gives the frequency and the peak
brightness temperature; a band the tests marked poor is labelled with the
failed test ids (qa/<pair>/qa.json). Writes compare.svg (real text, images
rasterised), compare.png and compare.json (peaks in MK, verdicts). No obsid
appears in this code.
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
from matplotlib.colors import PowerNorm  # noqa: E402
from matplotlib.patches import Circle  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "src"))
from quiet_paircars_aia import ensure_aia193  # noqa: E402
from solarburst.maps import aia_hpc_cutout  # noqa: E402

DATA = REPO / "data" / "qs"
AIA_FOV = 1400.0
NCOL = 6


def rj(jy, mhz, bmaj, bmin):
    """Rayleigh–Jeans brightness temperature (K) of Jy/beam with a beam in arcsec."""
    lam = 299792458.0 / (mhz * 1e6)
    om = math.pi * math.radians(bmaj / 3600) * math.radians(bmin / 3600) / (4 * math.log(2))
    return jy * 1e-26 * lam ** 2 / (2 * 1.380649e-23 * om)


def channel_maps(d: Path) -> list[tuple[str, float, np.ndarray, list]]:
    """(pair, MHz, T_B map in MK, extent) for every channel of every pair cube."""
    out = []
    for f in sorted(d.glob("paircars/*_qs.npz")):
        pair = f.stem.split("_ch")[-1].replace("_qs", "")
        z = np.load(f)
        for j, mhz in enumerate(z["freqs"]):
            b = z["beams"][j]
            tb = rj(np.nanmean(z["data"][:, j], axis=0), float(mhz), b[0], b[1]) / 1e6
            out.append((pair, float(mhz), tb, list(z["extent"])))
    return sorted(out, key=lambda x: x[1])


def verdicts(d: Path) -> dict[str, list[str]]:
    """Failed test ids per pair (only those that mark the band poor), from metrics.json."""
    m = json.loads((d / "metrics.json").read_text()) if (d / "metrics.json").exists() else {}
    return {p: sorted({r.split()[0] for r in v.get("poor_reasons", [])}) for p, v in m.get("qa", {}).items()}


def one(obsid: str) -> None:
    d = DATA / obsid
    dv = json.loads((d / "derive.json").read_text())
    rsun = dv["sun"]["radius_arcsec"]
    maps = channel_maps(d)
    if not maps:
        print(f"{obsid}: no maps yet")
        return
    poor = verdicts(d)
    aia_path = ensure_aia193(dv["mid"][:19])
    aia, aia_ext = aia_hpc_cutout(aia_path, fov_arcsec=AIA_FOV)
    pos = aia[np.isfinite(aia) & (aia > 0)]
    lo, hi = np.percentile(pos, [1, 99.7])
    nrow = math.ceil(len(maps) / NCOL)
    fig, axes = plt.subplots(nrow, NCOL, figsize=(2.6 * NCOL, 2.75 * nrow + 0.6), constrained_layout=True,
                             squeeze=False)
    peaks = {}
    for ax in axes.flat[len(maps):]:
        ax.axis("off")
    for ax, (pair, mhz, tb, ext) in zip(axes.flat, maps):
        ax.imshow(np.clip(aia, lo, hi), origin="lower", extent=aia_ext, cmap="sdoaia193",
                  norm=PowerNorm(0.35, lo, hi), rasterized=True)
        pk = float(np.nanmax(tb))
        ax.contour(tb, levels=[0.5 * pk], extent=ext, origin="lower", colors="white", linestyles="dashed",
                   linewidths=0.8)
        ax.contour(tb, levels=[0.8 * pk], extent=ext, origin="lower", colors="cyan", linewidths=0.8)
        ax.add_patch(Circle((0, 0), rsun, fill=False, color="0.7", lw=0.6))
        ax.set_xlim(-AIA_FOV, AIA_FOV)
        ax.set_ylim(-AIA_FOV, AIA_FOV)
        ax.set_aspect("equal")
        ax.set_xticks([-1000, 0, 1000])
        ax.set_yticks([-1000, 0, 1000])
        ax.tick_params(labelsize=7)
        bad = poor.get(pair, [])
        ax.set_title(f"{mhz:.2f} MHz, {pk:.2f} MK" + (f"\npoor: {', '.join(bad)}" if bad else ""),
                     fontsize=8.5, color="#b00020" if bad else "black")
        peaks[f"{mhz:.2f}"] = {"pair": pair, "peak_mk": round(pk, 3), "poor": bad}
    for ax in axes[:, 0]:
        ax.set_ylabel("Solar Y (″)", fontsize=8)
    for ax in axes[-1, :]:
        ax.set_xlabel("Solar X (″)", fontsize=8)
    t = aia_path.stem
    fig.suptitle(f"{dv['mid'][:10]}, mid-scan {dv['mid'][11:16]} UT: P-AIRCARS Stokes I contours (50 % dashed, "
                 f"80 %) over AIA 193 Å at {t[16:18]}:{t[18:20]}:{t[20:22]} UT. Grey circle: optical limb.",
                 x=0.01, ha="left", fontsize=10)
    fig.savefig(d / "compare.svg")
    fig.savefig(d / "compare.png", dpi=110)
    plt.close(fig)
    (d / "compare.json").write_text(json.dumps({"aia": t, "peaks": peaks}, indent=1))
    print(f"{obsid}: compare.svg, {len(maps)} channels")


def main() -> int:
    ids = sys.argv[1:] or [p.name for p in DATA.iterdir() if (p / "derive.json").exists()]
    for o in ids:
        one(o)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
