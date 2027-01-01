"""Step figures for one observation, from whatever products exist now.

    python -m qs.figs <root> <obsid>

Writes <root>/<obsid>/figs/<NN>_<column>_<step>.png and figs/index.json, a list of
{file, column, step, title, lede}. The gallery page shows them in this order
under "Steps". A figure whose inputs do not exist yet is left out; a figure that
fails is listed with its error so the page can omit it. Run again after every
finished stage (the controller does), so each step has its picture as soon as
it exists.
"""
from __future__ import annotations

import json
import math
import sys
import time
import traceback
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qs.common import load_catalogue, pair_mhz, read_json, recipe, tag_prefix, user, write_json  # noqa: E402
from qs.steps import P, pc_tag, pc_target_dir, rj_tb  # noqa: E402
from solarburst import figstyle as fs  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

RSUN_COLOR = "#7a4a1a"


def frame_seconds(times) -> float | None:
    """Length of the image frames (s): the mean step between the frame times
    ("YYYYmmddHHMMSS.s"), (last - first) / (n - 1), rounded to 0.1 s. P-AIRCARS asks
    for 10 s but splits the scan into whole frames: 10.0 s in 2015, 12.5 s on
    2024-2026 days (13 frames; the single steps scatter from 11.9 to 14 s). None
    for a single map."""
    from datetime import datetime
    t = sorted(datetime.strptime(str(x)[:14], "%Y%m%d%H%M%S").timestamp() + float("0" + str(x)[14:])
               for x in times)
    if len(t) < 2:
        return None
    return round((t[-1] - t[0]) / (len(t) - 1), 1)


def _frame_label(npzs) -> str:
    """"12.5 s" from the frame times of the day's cubes (10 s when unknown)."""
    for f in npzs:
        try:
            v = frame_seconds(np.load(f)["times"])
        except Exception:  # noqa: BLE001
            v = None
        if v:
            return f"{v:g} s"
    return "10 s"


def _pairs(d):
    return sorted(d["pairs"], key=lambda p: int(p.split("-")[0]))


def _grid(n, w=3.2, h=3.0, ncol=4):
    ncol = min(ncol, n)
    nrow = math.ceil(n / ncol)
    fig, axs = plt.subplots(nrow, ncol, figsize=(w * ncol, h * nrow + 0.6), constrained_layout=True, squeeze=False)
    for a in axs.ravel()[n:]:
        a.set_visible(False)
    return fig, axs.ravel()


def _marks(root, day) -> dict:
    """Channels to label instrumental (suspicious leakage table, test S06), all pairs."""
    qa = (read_json(root / day.obsid / "metrics.json") or {}).get("qa", {})
    return {c: w for p in qa.values() for c, w in (p.get("leakage_marks") or {}).items()}


def _heading(day, d):
    from datetime import datetime
    t0 = datetime.fromisoformat(min(p["t_first"] for p in d["pairs"].values()))
    t1 = datetime.fromisoformat(max(p["t_last"] for p in d["pairs"].values()))
    return f"{t0:%-d %B %Y}, {t0:%H:%M}–{t1:%H:%M} UT"


def _sun_circles(ax, rsun):
    for k in (1, 2):
        ax.add_patch(plt.Circle((0, 0), k * rsun, fill=False, color=RSUN_COLOR, lw=0.8, ls="-" if k == 1 else ":"))


def _tb_panel(ax, tb_k, extent, title, rsun, beam=None):
    fs.image_axes(ax)
    pk = np.nanmax(tb_k)
    show = np.where(tb_k >= 0.12 * pk, tb_k, np.nan) / 1e6
    im = ax.imshow(show, origin="lower", extent=extent, cmap="jet", vmin=0, vmax=pk / 1e6)
    ax.contour(tb_k / pk, levels=[0.5, 0.8], colors="w", linewidths=0.7, origin="lower", extent=extent,
               linestyles=["--", "-"])
    _sun_circles(ax, rsun)
    lim = 2500
    ax.set_xlim(-lim, lim)
    ax.set_ylim(-lim, lim)
    ax.set_title(title)
    ax.set_xlabel("Solar X (″)")
    ax.set_ylabel("Solar Y (″)")
    plt.colorbar(im, ax=ax, shrink=0.8, label="T_B (MK)")
    fs.note(ax, f"peak {pk / 1e6:.2f} MK", loc="tl")


def _rotate(img, deg):
    from scipy.ndimage import rotate
    return rotate(img, deg, reshape=False, order=1, cval=np.nan)


# ------------------------------------------------------------------ figures

def _save(fig, out):
    """PNG (thumbnails) and SVG with real text, for the pages (André, 28 Dec 2026: text in
    PNG figures looks pixelated). Maps and images stay embedded rasters inside the SVG."""
    fig.savefig(out, dpi=recipe()["figures"]["dpi"])
    fig.savefig(Path(out).with_suffix(".svg"), dpi=recipe()["figures"]["dpi"])


def fig_dynspec(root, day, d, out):
    """Raw cross-correlation amplitude against time and frequency, all pairs (step D4)."""
    from casacore.tables import table
    pairs = _pairs(d)
    fig, axs = _grid(len(pairs), 3.0, 2.4)
    for ax, p in zip(axs, pairs):
        t = table(d["pairs"][p]["ms"], ack=False)
        a1, a2 = t.getcol("ANTENNA1"), t.getcol("ANTENNA2")
        rows = np.where(a1 != a2)[0]
        sel = rows[:: max(1, len(rows) // 4000)]
        tt = t.getcol("TIME")[sel]
        data = np.array([t.getcell("DATA", int(r)) for r in sel])
        flag = np.array([t.getcell("FLAG", int(r)) for r in sel])
        t.close()
        amp = np.abs(data[..., 0] + data[..., -1])
        amp[flag[..., 0] | flag[..., -1]] = np.nan
        ut = np.unique(tt)
        ds = np.array([np.nanmedian(amp[tt == u], axis=0) for u in ut])
        f = np.array(d["pairs"][p]["freq_mhz"])
        ax.imshow(ds.T, aspect="auto", origin="lower", cmap="viridis",
                  extent=[0, (ut[-1] - ut[0]), f[0], f[-1]],
                  vmin=np.nanpercentile(ds, 2), vmax=np.nanpercentile(ds, 98))
        fs.image_axes(ax)
        ax.set_title(f"{pair_mhz(p):.1f} MHz (ch {p})")
        ax.set_xlabel("time since start (s)")
        ax.set_ylabel("MHz")
    fs.suptitle(fig, f"{_heading(day, d)}: raw visibilities, median |XX+YY| over cross-correlations "
                     "against time and frequency")
    _save(fig, out)
    plt.close(fig)
    return ("Data", "Raw dynamic spectrum",
            f"Median amplitude of XX+YY over a sample of cross-correlations, per coarse-channel pair, "
            f"before calibration; AOFlagger off ({recipe()['data']['time_res_s']} s, {recipe()['data']['freq_res_khz']:g} kHz).")


def _selfcheck(root, day, d, out, solver, column):
    pairs = [p for p in _pairs(d) if (root / day.obsid / "selfcheck" / f"{p}_{solver}.fits").exists()]
    if not pairs:
        return None
    from astropy.io import fits
    m = read_json(root / day.obsid / "metrics.json").get("selfcheck", {})
    fig, axs = _grid(len(pairs), 3.0, 3.0)
    for ax, p in zip(axs, pairs):
        with fits.open(root / day.obsid / "selfcheck" / f"{p}_{solver}.fits") as h:
            img = np.squeeze(h[0].data)
            cell = abs(h[0].header["CDELT1"]) * 60
        n = img.shape[0]
        half = n * cell / 2
        fs.image_axes(ax)
        ax.imshow(img, origin="lower", cmap="inferno", extent=[half, -half, -half, half],
                  vmin=0, vmax=np.nanmax(img))
        ax.plot(0, 0, "+", color="cyan", ms=10)
        ax.set_xlim(60, -60)
        ax.set_ylim(-60, 60)
        ax.set_xlabel("ΔRA (′)")
        ax.set_ylabel("ΔDec (′)")
        ax.set_title(f"{pair_mhz(p):.1f} MHz")
        s = m.get(p, {}).get(solver, {})
        fs.note(ax, f"peak/rms {s.get('peak_over_rms', float('nan')):.0f}, "
                    f"offset {s.get('peak_offset_arcsec', float('nan')):.0f}″")
    fs.suptitle(fig, f"{day.cal_name} {day.cal} imaged with the {column} bandpass "
                     f"(calibrator for {_heading(day, d)})")
    _save(fig, out)
    plt.close(fig)
    sc = recipe()["selfcheck"]
    return (column, "Calibrator imaged with its own solutions",
            f"{day.cal_name} {day.cal} with the {column} solutions applied to itself; Briggs {sc['robust']}, "
            f"{sc['cell_arcsec']}″ cells, Hogbom niter {sc['niter']}. Cyan cross: catalogue position.")


def _pc_caltab(day, d, p):
    return P / "out" / pc_tag(day.obsid, p, "self") / d["datedir"] / "calibrators" / "caltables"


def fig_pc_solutions(root, day, d, out, kind):
    from casacore.tables import table
    pairs = []
    for p in _pairs(d):
        if kind == "bcal":
            tabs = sorted(_pc_caltab(day, d, p).glob(f"calibrator_{day.cal}_ch_*.bcal")) if day.cal else []
        else:
            base = pc_target_dir(day.obsid, p, "self", d["datedir"])
            tabs = sorted(base.parent.rglob("*.gcal"))[:2]
        if tabs:
            pairs.append((p, tabs))
    if not pairs:
        return None
    # rows of 4 bands, amplitude above phase (one row of 12 bands was unreadable at page width, André 31 Dec 2026)
    ncol = min(4, len(pairs))
    nrow = math.ceil(len(pairs) / ncol)
    grid = plt.figure(figsize=(3.6 * ncol, 4.6 * nrow + 0.5), constrained_layout=True)
    gax = grid.subplots(2 * nrow, ncol, squeeze=False)
    fig = grid
    for k in range(len(pairs), nrow * ncol):
        gax[2 * (k // ncol), k % ncol].axis("off"); gax[2 * (k // ncol) + 1, k % ncol].axis("off")
    for j, (p, tabs) in enumerate(pairs):
        axs = gax[[2 * (j // ncol), 2 * (j // ncol) + 1]][:, [j % ncol]]
        j = 0
        for tab in tabs:
            t = table(str(tab), ack=False)
            g, fl = t.getcol("CPARAM"), t.getcol("FLAG")
            t.close()
            g = np.where(fl, np.nan, g)[..., 0]
            x = np.arange(g.shape[0]) if kind == "gcal" else None
            if kind == "bcal":
                for row in g:
                    axs[0, j].plot(np.abs(row), lw=0.5, color=fs.C1, alpha=0.4)
                    axs[1, j].plot(np.degrees(np.angle(row)), lw=0.5, color=fs.C2, alpha=0.4)
            else:
                axs[0, j].plot(x, np.abs(g).mean(axis=-1), ".", ms=2, color=fs.C1)
                axs[1, j].plot(x, np.degrees(np.angle(g)).mean(axis=-1), ".", ms=2, color=fs.C2)
        axs[0, j].set_title(f"{pair_mhz(p):.1f} MHz")
        axs[0, j].set_ylabel("amplitude")
        axs[1, j].set_ylabel("phase (deg)")
        axs[1, j].set_xlabel("channel" if kind == "bcal" else "solution row")
    what = "calibrator bandpass (bcal)" if kind == "bcal" else "self-calibration gains (gcal)"
    fs.suptitle(fig, f"{_heading(day, d)}: P-AIRCARS {what}")
    _save(fig, out)
    plt.close(fig)
    if kind == "bcal":
        return ("P-AIRCARS", "Calibrator bandpass",
                f"P-AIRCARS bandpass on {day.cal_name} {day.cal} against its sky model (hyperdrive, GGSM, FEE beam); "
                "amplitude and phase per tile and channel.")
    return ("P-AIRCARS", "Self-calibration gains", "P-AIRCARS intensity self-calibration on the Sun; amplitude and phase.")


def fig_pc_xfit(root, day, d, out):
    """Cross-hand phase per fine channel (pass 1) and the fit over the day (pc_xfit, F23)."""
    tsv = root / day.obsid / "xfit.tsv"
    if not tsv.exists():
        return None
    import csv
    rows = list(csv.DictReader(open(tsv), delimiter="\t"))
    f = np.array([float(r["mhz"]) for r in rows])
    ph = np.array([float(r["phase_deg"]) for r in rows])
    fit = np.array([float(r["fit_deg"]) for r in rows])
    dev = np.array([float(r["dev_deg"]) for r in rows])
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(8.0, 5.2), sharex=True, constrained_layout=True,
                                 gridspec_kw={"height_ratios": [2, 1]})
    a1.plot(f, ph, "o", ms=3, color=fs.C1, label="P-AIRCARS, per fine channel (used in the first run)")
    a1.plot(f, fit, "-", lw=1.2, color=fs.C2, label="fit over all channels (used in the second run)")
    a1.set_ylabel("cross-hand phase (deg)")
    a1.set_ylim(-185, 185)
    a1.legend(loc="lower left", fontsize=8)
    a2.plot(f, dev, "o", ms=3, color=fs.C4)
    a2.set_ylabel("difference (deg)")
    a2.set_xlabel("frequency (MHz)")
    a2.set_ylim(0, 185)
    fs.suptitle(fig, f"{_heading(day, d)}: cross-hand phase of {day.cal_name} {day.cal}")
    svg = out.with_suffix(".svg")
    fig.savefig(svg)
    plt.close(fig)
    big = sorted({r["pair"] for r, dv in zip(rows, dev) if dv > 30}, key=lambda p: int(p.split("-")[0]))
    return ("P-AIRCARS", "Cross-hand phase fitted over the day",
            f"The calibrator's cross-hand phase per fine channel, as P-AIRCARS solved it, and its fit over all coarse "
            f"channels (P-AIRCARS's own fitted_crossphase). P-AIRCARS fits it itself only for calibrator channels of "
            f"40 kHz or less; here the calibrator has wider channels, so every pair was run again with the fit. "
            f"Pairs with a channel more than 30° from the fit: {', '.join(big) or 'none'}.")


def fig_pc_maps(root, day, d, out, label):
    pairs = []
    for p in _pairs(d):
        npz = Path(f"/scratch/{user()}/overnight/analysis/{pc_tag(day.obsid, p, label)}_qs.npz")
        if npz.exists():
            pairs.append((p, npz))
    if not pairs:
        return None
    fig, axs = _grid(len(pairs), 3.3, 3.0)
    marks = _marks(root, day)
    for ax, (p, npz) in zip(axs, pairs):
        z = np.load(npz)
        j = int(np.argmin(np.abs(z["freqs"] - pair_mhz(p))))
        b = z["beams"][j]
        tb = rj_tb(np.nanmean(z["data"][:, j], axis=0), float(z["freqs"][j]), b[0], b[1])
        _tb_panel(ax, tb, list(z["extent"]), f"{float(z['freqs'][j]):.2f} MHz", d["sun"]["radius_arcsec"])
        if what := marks.get(str(round(float(z["freqs"][j]) / 1.28))):
            ax.text(0.98, 0.02, "instrumental:\n" + " and\n".join(what) + "\nnot reliable", transform=ax.transAxes,
                    ha="right", va="bottom", fontsize=6, color="white", bbox=dict(fc="#b00020", ec="none", alpha=0.9))
    what = "with self-calibration"
    fl = _frame_label([npz for _, npz in pairs])
    fs.suptitle(fig, f"{_heading(day, d)}: P-AIRCARS, mean of the {fl} maps, Rayleigh–Jeans brightness temperature")
    _save(fig, out)
    plt.close(fig)
    return ("P-AIRCARS", "Maps " + what,
            f"P-AIRCARS Stokes I (full-Stokes run), Briggs 0, mean of the {fl} maps over the interior scan, "
            "primary-beam corrected, helioprojective; "
            "Rayleigh–Jeans T_B with each map's restoring beam.")


def fig_aia24(root, day, d, out):
    """All coarse channels, scan mean, with AIA 193 Å (scripts/quiet_aia24.py): two figures,
    25_pc_aia24_maps (the maps) and 26_pc_aia24_overlay (AIA with 30/50/70/90 % contours)."""
    import os
    import subprocess
    cubes = Path(f"/scratch/{user()}/overnight/analysis")
    npzs = sorted(cubes.glob(f"{tag_prefix()}{recipe()['version']}_{day.obsid}_ch*_qs.npz"))
    if not npzs:
        return None
    fl = _frame_label(npzs)
    aia = Path(os.environ.get("QS_AIA_DIR") or f"/scratch/{user()}/qs/aia")
    aia.mkdir(parents=True, exist_ok=True)
    bin_ = Path(__file__).resolve().parents[1]
    subprocess.run(["python", str(bin_ / "quiet_aia24.py"), day.obsid, "--cubes", str(cubes), "--out", str(out.parent),
                    "--run-prefix", f"{tag_prefix()}{recipe()['version']}",
                    "--marks", json.dumps(_marks(root, day)),
                    "--names", "25_pc_aia24_maps", "26_pc_aia24_overlay"],
                   env=dict(os.environ, QS_AIA_DIR=str(aia), MPLBACKEND="Agg"), check=True)
    return ("P-AIRCARS", "All channels with AIA 193 Å",
            "Stokes I of every coarse channel, mean over the scan; first panel AIA 193 Å with every channel's 50 % contour.")


def fig_goes_dynspec(root, day, d, out):
    """GOES X-rays and the MWA dynamic spectrum of all channels (scripts/quiet_ds_goes.py),
    from P-AIRCARS's own dynamic spectra (<target>/dynamic_spectra/*_ds.npy, kept at clean-up).
    GOES files are cached in <status dir>/goes (QS_GOES_DIR)."""
    import os
    import subprocess
    from qs.steps import P, pc_tag
    pat = str(P / "out" / pc_tag(day.obsid, "*", "self") / "*" / f"{day.obsid}_target"
              / "dynamic_spectra" / "freq_*_ds.npy")
    import glob as _g
    if not _g.glob(pat):
        return None
    goes = Path(os.environ.get("QS_GOES_DIR") or f"/scratch/{user()}/qs/goes")
    bin_ = Path(__file__).resolve().parents[1]
    subprocess.run(["python", str(bin_ / "quiet_ds_goes.py"), day.obsid, pat, str(out.with_suffix("")),
                    "--goes", str(goes), "--title", f"{_heading(day, d)}: GOES and MWA dynamic spectrum"],
                   env=dict(os.environ, MPLBACKEND="Agg"), check=True)
    return ("Context", "GOES and MWA dynamic spectrum",
            "GOES-15 X-rays for ±4 h around the scan and during it; MWA dynamic spectrum of every channel "
            "from the shortest baselines (P-AIRCARS, flux density, 2 s), and light curves per band.")


def fig_movie(root, day, d, out):
    """The movie of all channels, one frame per image (quiet_aia24.py --movie): 27_pc_movie.gif, first frame as .png."""
    import os
    import subprocess
    cubes = Path(f"/scratch/{user()}/overnight/analysis")
    npzs = sorted(cubes.glob(f"{tag_prefix()}{recipe()['version']}_{day.obsid}_ch*_qs.npz"))
    if not npzs:
        return None
    fl = _frame_label(npzs)
    aia = Path(os.environ.get("QS_AIA_DIR") or f"/scratch/{user()}/qs/aia")
    bin_ = Path(__file__).resolve().parents[1]
    subprocess.run(["python", str(bin_ / "quiet_aia24.py"), day.obsid, "--cubes", str(cubes), "--out", str(out.parent),
                    "--run-prefix", f"{tag_prefix()}{recipe()['version']}",
                    "--marks", json.dumps(_marks(root, day)), "--movie", out.stem], env=dict(os.environ, QS_AIA_DIR=str(aia), MPLBACKEND="Agg"), check=True)
    return ("P-AIRCARS", f"All channels, {fl} frames, movie",
            f"Stokes I of every coarse channel, one movie frame per {fl} image over the scan (jet 0–1.6 MK); "
            "first panel AIA 193 Å with each channel's 50 % contour of that frame.")


FIGS = [
    ("00_data_dynspec", fig_dynspec),
    ("01_goes_dynspec", fig_goes_dynspec),
    ("20_pc_bcal", lambda r, day, d, o: fig_pc_solutions(r, day, d, o, "bcal")),
    ("21_pc_selfcheck", lambda r, day, d, o: _selfcheck(r, day, d, o, "paircars", "P-AIRCARS")),
    ("22_pc_gcal", lambda r, day, d, o: fig_pc_solutions(r, day, d, o, "gcal")),
    ("23_pc_xfit", fig_pc_xfit),
    ("24_pc_self", lambda r, day, d, o: fig_pc_maps(r, day, d, o, "self")),
    ("25_pc_aia24_maps", fig_aia24),
    ("27_pc_movie", fig_movie),
]


def main(argv: list[str] | None = None) -> int:
    a = argv or sys.argv[1:]
    root, obsid = Path(a[0]), a[1]
    only = set(a[2:])          # file stems to redo; the other figures stay as they are
    day = next(x for x in load_catalogue() if x.obsid == obsid)
    d = read_json(root / obsid / "derive.json")
    figdir = root / obsid / "figs"
    figdir.mkdir(parents=True, exist_ok=True)
    index = []
    done = read_json(figdir / "index.json").get("figures", [])
    have_dyn = any(e.get("file", "").startswith("00_") and not e.get("error") for e in done)
    for name, fn in FIGS:
        if only and name not in only:
            index += [e for e in done if Path(e.get("file", "")).stem == name]
            continue
        if name.startswith("00_") and have_dyn:
            index.append(next(e for e in done if e.get("file", "").startswith("00_")))
            continue
        out = figdir / f"{name}.png"
        try:
            res = fn(root, day, d, out)
            if res:
                col, step, lede = res
                index.append({"file": out.name, "column": col, "step": step, "lede": lede})
                if not out.exists() and out.with_suffix(".svg").exists():
                    index[-1]["file"] = out.with_suffix(".svg").name
                    index[-1]["files"] = [out.with_suffix(".svg").name]
                if name == "27_pc_movie" and out.with_suffix(".gif").exists():
                    index[-1]["files"] = ["27_pc_movie.gif"]
                if name == "25_pc_aia24_maps":
                    index[-1]["files"] = ["25_pc_aia24_maps.svg"]   # the AIA overlay page is not shown (André, 23 Dec)
                # when the figure was made (André, 28 Dec 2026: every image says when it was generated)
                shown = figdir / (index[-1].get("files") or [index[-1]["file"]])[0]
                if shown.exists():
                    index[-1]["made"] = time.strftime("%Y-%m-%d %H:%M", time.localtime(shown.stat().st_mtime))
        except Exception as e:  # noqa: BLE001
            prev = next((x for x in done if x.get("file") in (out.name, out.with_suffix(".svg").name)
                         and not x.get("error")), None)
            if prev and (figdir / prev["file"]).exists():
                # a rerun that fails keeps the figure made before (28 Dec 2026)
                index.append(dict(prev, rerun_error=f"{type(e).__name__}: {e}"))
            else:
                index.append({"file": out.name, "error": f"{type(e).__name__}: {e}"})
            traceback.print_exc()
    write_json(figdir / "index.json", {"obsid": obsid, "recipe": recipe()["version"], "figures": index})
    print(f"FIGS_OK {obsid} {sum(1 for e in index if not e.get('error'))} figures, "
          f"{sum(1 for e in index if e.get('error'))} errors")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
