#!/usr/bin/env python3
"""1 December 2015, 3C444 test: one 280 s P-AIRCARS Stokes I image per coarse channel
(24 bands, 1.28 MHz each), all 24 channels calibrated in one run with 3C444 1132988648
(07:03 UT, +3.3 h), 2 s data. Two runs: without and with polarisation calibration.

Figures (figures/quiet2015/dec1_3c444/):
  dec1_3c444_<run>_I.png/.svg  5 x 5: AIA 193 Å 03:51:17 with every band's 50 % contour, then
                               the 24 Stokes I maps (layout of dec4_aia24.py).
  dec1_3c444_vs_cena.png/.svg  the eight frequencies of the Cen A gallery maps (four pairs,
                               both coarse channels): Cen A map | 3C444 no polcal | 3C444 polcal.
Table: figures/quiet2015/dec1_3c444/dec1_3c444_vs_cena.tsv  peak T_B, peak position and the
centroid of the region above 50 % of the peak, per map.

    python scripts/dec1_3c444_aia24.py

Input: data/quiet2015/dec1_3c444/<run>/dec1_<freq>.npz (scripts/calculon/paircars_iquv/iquv_crop.py
on the run's image folder), data/quiet2015/1132976944_ch<pair>_quiet.npz (Cen A gallery run).
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dec4_aia24 as m  # noqa: E402
from quiet_paircars_aia import CUT_FRAC, FOV  # noqa: E402

from solarburst.config import REPO_ROOT  # noqa: E402
from solarburst.maps import beam_solid_angle_sr  # noqa: E402

DATA = REPO_ROOT / "data" / "quiet2015"
SRC = DATA / "dec1_3c444"
OUT = REPO_ROOT / "figures" / "quiet2015" / "dec1_3c444"
RUNS = {
    "nopolcal": "P-AIRCARS Stokes I, 3C444 + intensity self-cal, no polarisation calibration",
    "polcal": "P-AIRCARS full Stokes with polarisation calibration, 3C444 + self-cal; Stokes I shown",
}
HEAD = ("1 December 2015, 03:48:55–03:53:34 UT (280 s), 2 s data, all 24 coarse channels in one run,\n"
        "calibrator 3C444 1132988648 (07:03 UT). ")
CENA_PAIRS = ("84-85", "125-126", "169-170", "187-188")
K_B, C = 1.380649e-23, 299792458.0


def load(src: Path) -> list[dict]:
    recs = []
    for f in sorted(src.glob("dec1_*.npz"), key=lambda p: float(p.stem.split("_")[1])):
        z = np.load(f)
        d = z["data"][0].astype(np.float64)  # (npol, y, x) Jy/beam, Stokes I first
        bmaj, bmin, bpa = (float(x) for x in z["beams"][0])
        nu = float(z["freq_mhz"]) * 1e6
        om = beam_solid_angle_sr(bmaj / 3600.0, bmin / 3600.0)
        tb = d[0] * 1e-26 * C**2 / (2.0 * K_B * nu**2 * om) / 1e6
        recs.append({"f": nu / 1e6, "d": d, "tb": tb, "ext": np.asarray(z["extent"]),
                     "beam": (bmaj, bmin, bpa), "time": str(z["times"][0])})
    return recs


_aia_panel = m.aia_panel


def aia_panel(ax, recs) -> None:
    _aia_panel(ax, recs)
    ax.set_title("AIA 193 Å 03:51:17 + 50 % contours", fontsize=9)


def measure(tb: np.ndarray, ext) -> dict:
    ny, nx = tb.shape
    x = np.linspace(ext[0], ext[1], nx, endpoint=False) + (ext[1] - ext[0]) / nx / 2
    y = np.linspace(ext[2], ext[3], ny, endpoint=False) + (ext[3] - ext[2]) / ny / 2
    t = np.where(np.isfinite(tb), tb, -np.inf)
    iy, ix = np.unravel_index(np.argmax(t), t.shape)
    peak = float(tb[iy, ix])
    w = np.where(t > 0.5 * peak, tb, 0.0)
    X, Y = np.meshgrid(x, y)
    return {"peak_mk": peak, "peak_x": float(x[ix]), "peak_y": float(y[iy]),
            "c50_x": float((w * X).sum() / w.sum()), "c50_y": float((w * Y).sum() / w.sum())}


def cena_maps() -> list[dict]:
    recs = []
    for pair in CENA_PAIRS:
        z = np.load(DATA / f"1132976944_ch{pair}_quiet.npz")
        freqs = np.asarray(z["freqs"], dtype=np.float64)
        for k, f in enumerate(freqs):
            img = np.nanmean(np.asarray(z["data"], dtype=np.float64)[:, k], axis=0)
            bmaj, bmin = (float(v) for v in z["beams"][k][:2])
            bpa = float(z["beams"][k][2]) if len(z["beams"][k]) > 2 else 0.0
            om = beam_solid_angle_sr(bmaj / 3600.0, bmin / 3600.0)
            tb = img * 1e-26 * C**2 / (2.0 * K_B * (f * 1e6) ** 2 * om) / 1e6
            recs.append({"f": float(f), "tb": tb, "ext": np.asarray(z["extent"], dtype=np.float64),
                         "beam": (bmaj, bmin, bpa)})
    return recs


def panel(ax, r, title, vmax) -> None:
    tb = r["tb"]
    peak = float(np.nanmax(tb))
    im = ax.imshow(np.where(tb > CUT_FRAC * peak, tb, np.nan), origin="lower", extent=r["ext"],
                   cmap="jet", vmin=0.0, vmax=vmax, interpolation="nearest")
    ax.contour(tb, levels=[f * peak for f in (0.5, 0.8)], extent=r["ext"], origin="lower",
               colors="black", linewidths=0.6)
    m.frame(ax, r)
    ax.set_title(title, fontsize=9)
    ax.text(0.03, 0.97, f"peak {peak:.2f} MK", transform=ax.transAxes, va="top", fontsize=8,
            color="white", bbox=dict(boxstyle="round,pad=0.15", fc="black", alpha=0.5, lw=0))
    return im


def compare(runs: dict, cena: list[dict]) -> tuple[Path, Path]:
    rows = ["freq_mhz\tmap\tpeak_mk\tpeak_x\tpeak_y\tc50_x\tc50_y\tbmaj\tbmin"]
    vmax = m.VMAX_MK
    fig, axes = plt.subplots(len(cena), 1 + len(runs), figsize=(3.4 * (1 + len(runs)), 3.3 * len(cena)),
                             constrained_layout=True)
    im = None
    for i, c in enumerate(cena):
        cols = [("Cen A, per-pair run (gallery)", c)]
        for name, recs in runs.items():
            r = min(recs, key=lambda q: abs(q["f"] - c["f"]))
            cols.append((f"3C444, {name}", r if abs(r["f"] - c["f"]) < 0.05 else None))
        for j, (lab, r) in enumerate(cols):
            if r is None:
                axes[i, j].set_axis_off()
                axes[i, j].set_title(f"{c['f']:.2f} MHz, {lab}: no image", fontsize=9)
                continue
            im = panel(axes[i, j], r, f"{r['f']:.2f} MHz, {lab}", vmax)
            q = measure(r["tb"], r["ext"])
            rows.append(f"{r['f']:.2f}\t{lab}\t{q['peak_mk']:.3f}\t{q['peak_x']:.0f}\t{q['peak_y']:.0f}\t"
                        f"{q['c50_x']:.0f}\t{q['c50_y']:.0f}\t{r['beam'][0]:.0f}\t{r['beam'][1]:.0f}")
    fig.colorbar(im, ax=axes, fraction=0.02, pad=0.01).set_label("Stokes I brightness temperature (MK)")
    fig.suptitle("1 December 2015, 280 s maps: Cen A 1132966928 (0.5 s data, one run per pair) against\n"
                 "3C444 1132988648 (2 s data, all 24 channels in one run).\nRayleigh–Jeans T_B with each "
                 "map's beam, 0–1.4 MK;\ncontours 50 / 80 % of each map's peak; circles 1 and 2 R☉.",
                 fontsize=11)
    png = OUT / "dec1_3c444_vs_cena.png"
    fig.savefig(png, dpi=90)
    fig.savefig(png.with_suffix(".svg"))
    plt.close(fig)
    tsv = OUT / "dec1_3c444_vs_cena.tsv"
    tsv.write_text("\n".join(rows) + "\n")
    return png, tsv


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    m.OUT = OUT
    m.AIA_TIME = "2015-12-01T03:51:15"
    m.aia_panel = aia_panel
    runs = {}
    for name, desc in RUNS.items():
        src = SRC / name
        if not src.is_dir():
            print(f"no {src}; skipped")
            continue
        recs = load(src)
        print(f"{name}: {len(recs)} bands")
        m.STEM = f"dec1_3c444_{name}"
        m.TITLE = HEAD + desc + ",\none image per 1.28 MHz coarse channel, Briggs 0"
        p = m.mosaic_I(recs)
        print(f"wrote {p}")
        for r in recs:
            print(f"  {r['f']:7.2f} MHz  peak {np.nanmax(r['tb']):.3f} MK  beam {r['beam'][0]:.0f}x{r['beam'][1]:.0f}")
        runs[name] = recs
    if runs:
        for p in compare(runs, cena_maps()):
            print(f"wrote {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
