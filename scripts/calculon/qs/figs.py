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
import traceback
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qs.common import load_catalogue, pair_mhz, read_json, recipe, user, write_json  # noqa: E402
from qs.steps import P, pc_tag, pc_target_dir, rj_tb  # noqa: E402
from solarburst import figstyle as fs  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

RSUN_COLOR = "#7a4a1a"


def _pairs(d):
    return sorted(d["pairs"], key=lambda p: int(p.split("-")[0]))


def _grid(n, w=3.2, h=3.0, ncol=4):
    ncol = min(ncol, n)
    nrow = math.ceil(n / ncol)
    fig, axs = plt.subplots(nrow, ncol, figsize=(w * ncol, h * nrow + 0.6), constrained_layout=True, squeeze=False)
    for a in axs.ravel()[n:]:
        a.set_visible(False)
    return fig, axs.ravel()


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
    fig.savefig(out, dpi=recipe()["figures"]["dpi"])
    plt.close(fig)
    return ("Data", "Raw dynamic spectrum",
            f"Median amplitude of XX+YY over a sample of cross-correlations, per coarse-channel pair, "
            f"before calibration; AOFlagger off ({recipe()['data']['time_res_s']} s, {recipe()['data']['freq_res_khz']:g} kHz).")


def fig_casa_bandpass(root, day, d, out):
    from casacore.tables import table
    pairs = [p for p in _pairs(d) if (root / day.obsid / "casa" / p / "cal.p").exists()]
    if not pairs:
        return None
    m = read_json(root / day.obsid / "metrics.json").get("casa", {})
    fig, axs = _grid(len(pairs), 3.0, 2.4)
    for ax, p in zip(axs, pairs):
        t = table(str(root / day.obsid / "casa" / p / "cal.p"), ack=False)
        g, fl = t.getcol("CPARAM"), t.getcol("FLAG")   # (row=ant, chan, pol)
        t.close()
        ph = np.degrees(np.angle(g[..., 0]))
        ph[fl[..., 0]] = np.nan
        for row in ph:
            ax.plot(row, lw=0.5, color=fs.C1, alpha=0.4)
        bp = m.get(p, {}).get("bandpass", {})
        ax.set_title(f"{pair_mhz(p):.1f} MHz")
        ax.set_xlabel("channel")
        ax.set_ylabel("phase (deg)")
        ax.set_ylim(-180, 180)
        fs.note(ax, f"flagged {bp.get('flagged', float('nan')) * 100:.0f} %, "
                    f"scatter {bp.get('phase_sd_chan_deg', float('nan')):.1f}°")
    fs.suptitle(fig, f"{_heading(day, d)}: CASA phase-only bandpass from {day.cal_name} {day.cal}, XX phase per tile")
    fig.savefig(out, dpi=recipe()["figures"]["dpi"])
    plt.close(fig)
    bp = recipe()["casa"]["bandpass"]
    return ("CASA", "Calibrator bandpass",
            f"CASA bandpass on {day.cal_name} {day.cal} ({bp['model']} model, solint {bp['solint']}, "
            f"SNR ≥ {bp['minsnr']}), amplitudes set to 1. One line per tile.")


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
    fig.savefig(out, dpi=recipe()["figures"]["dpi"])
    plt.close(fig)
    sc = recipe()["casa"]["selfcheck"]
    return (column, "Calibrator imaged with its own solutions",
            f"{day.cal_name} {day.cal} with the {column} solutions applied to itself; Briggs {sc['robust']}, "
            f"{sc['cell_arcsec']}″ cells, Hogbom niter {sc['niter']}. Cyan cross: catalogue position.")


def fig_casa_frame(root, day, d, out):
    from astropy.io import fits
    pairs = [p for p in _pairs(d) if list((root / day.obsid / "casa" / p / "frames").glob("*.fits"))]
    if not pairs:
        return None
    fig, axs = _grid(len(pairs), 3.0, 3.0)
    for ax, p in zip(axs, pairs):
        fr = sorted((root / day.obsid / "casa" / p / "frames").glob("*.fits"))
        f = fr[len(fr) // 2]
        with fits.open(f) as h:
            img = np.squeeze(h[0].data)
            cell = abs(h[0].header["CDELT1"]) * 3600
        n = img.shape[0]
        half = n * cell / 2
        fs.image_axes(ax)
        im = ax.imshow(img, origin="lower", cmap="inferno", extent=[-half, half, -half, half])
        ax.set_xlim(-3 * 3600, 3 * 3600)
        ax.set_ylim(-3 * 3600, 3 * 3600)
        ax.set_title(f"{pair_mhz(p):.1f} MHz, frame {fr.index(f)} of {len(fr)}")
        ax.set_xlabel("offset from pointing (″)")
        plt.colorbar(im, ax=ax, shrink=0.8, label="Jy/beam")
    fs.suptitle(fig, f"{_heading(day, d)}: one CASA SuperUniform 0.5 s frame per band (Jy/beam, mid-scan)")
    fig.savefig(out, dpi=recipe()["figures"]["dpi"])
    plt.close(fig)
    fr = recipe()["casa"]["frames"]
    return ("CASA", "One 0.5 s frame",
            f"CASA SuperUniform, Hogbom niter {fr['niter']}, {fr['imsize']}², {fr['cell_arcsec']}″, from "
            "CORRECTED_DATA, at mid-scan. Before flux scaling.")


def fig_casa_mean(root, day, d, out):
    pairs = [p for p in _pairs(d) if (root / day.obsid / "casa" / p / "mean_tb.npz").exists()]
    if not pairs:
        return None
    m = read_json(root / day.obsid / "metrics.json").get("casa", {})
    fig, axs = _grid(len(pairs), 3.3, 3.0)
    for ax, p in zip(axs, pairs):
        z = np.load(root / day.obsid / "casa" / p / "mean_tb.npz")
        tb = _rotate(z["tb"], d["sun"]["p_angle_deg"])
        _tb_panel(ax, tb, list(z["extent"]), f"{pair_mhz(p):.1f} MHz", d["sun"]["radius_arcsec"])
        mm = m.get(p, {})
        fs.note(ax, f"kept {mm.get('frames_kept')}/{mm.get('frames_total')}, S☉ {mm.get('s_odot_sfu', float('nan')):.2f} sfu")
    fs.suptitle(fig, f"{_heading(day, d)}: CASA mean brightness temperature, Mohan 5σ, Haslam at this pointing")
    fig.savefig(out, dpi=recipe()["figures"]["dpi"])
    plt.close(fig)
    return ("CASA", "Mean brightness temperature",
            "Mohan & Oberoi 2017 F(ν) per frame with S☉ from Oberoi 2017 and Haslam 1982 at this pointing; "
            "frames kept at 5σ, averaged, rotated by the P-angle to solar north. Values below 12 % of the "
            "peak masked; contours 50 % (dashed) and 80 %; circles at 1 and 2 R☉.")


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
    fig, axs = plt.subplots(2, len(pairs), figsize=(3.0 * len(pairs), 5.0), constrained_layout=True, squeeze=False)
    for j, (p, tabs) in enumerate(pairs):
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
    fig.savefig(out, dpi=recipe()["figures"]["dpi"])
    plt.close(fig)
    if kind == "bcal":
        return ("P-AIRCARS", "Calibrator bandpass",
                f"P-AIRCARS bandpass on {day.cal_name} {day.cal} against its sky model (hyperdrive, GGSM, FEE beam); "
                "amplitude and phase per tile and channel.")
    return ("P-AIRCARS", "Self-calibration gains", "P-AIRCARS intensity self-calibration on the Sun; amplitude and phase.")


def fig_pc_maps(root, day, d, out, label):
    pairs = []
    for p in _pairs(d):
        npz = Path(f"/scratch/{user()}/overnight/analysis/{pc_tag(day.obsid, p, label)}_"
                   f"{'qs' if label == 'self' else 'noself'}.npz")
        if npz.exists():
            pairs.append((p, npz))
    if not pairs:
        return None
    fig, axs = _grid(len(pairs), 3.3, 3.0)
    for ax, (p, npz) in zip(axs, pairs):
        z = np.load(npz)
        j = int(np.argmin(np.abs(z["freqs"] - pair_mhz(p))))
        b = z["beams"][j]
        tb = rj_tb(np.nanmean(z["data"][:, j], axis=0), float(z["freqs"][j]), b[0], b[1])
        _tb_panel(ax, tb, list(z["extent"]), f"{float(z['freqs'][j]):.2f} MHz", d["sun"]["radius_arcsec"])
    what = "with self-calibration" if label == "self" else "calibrator solutions only"
    fs.suptitle(fig, f"{_heading(day, d)}: P-AIRCARS, {what}, Rayleigh–Jeans brightness temperature")
    fig.savefig(out, dpi=recipe()["figures"]["dpi"])
    plt.close(fig)
    return ("P-AIRCARS", "Maps " + what,
            "P-AIRCARS Stokes I, Briggs 0, one map over the interior scan, primary-beam corrected, helioprojective; "
            "Rayleigh–Jeans T_B with each map's restoring beam.")


def fig_rapthor(root, day, d, out):
    m = read_json(root / day.obsid / "metrics.json").get("rapthor", {})
    chans = sorted((c for c, v in m.items() if v.get("final_image")), key=int)
    if not chans:
        return None
    from astropy.io import fits
    fig, axs = plt.subplots(2, len(chans), figsize=(3.0 * len(chans), 5.8), constrained_layout=True, squeeze=False)
    for j, c in enumerate(chans):
        imgs = sorted(Path(m[c]["final_image"]).parents[1].glob("image_*/field-MFS-image-pb.fits*"))
        for i, f in enumerate([imgs[0], imgs[-1]]):
            with fits.open(f) as h:
                hdu = h[1] if len(h) > 1 and h[0].data is None else h[0]
                img = np.squeeze(hdu.data)
            ax = axs[i, j]
            fs.image_axes(ax)
            ax.imshow(img, origin="lower", cmap="inferno")
            ax.set_title(f"{float(m[c]['mhz']):.2f} MHz, {f.parent.name}")
            ax.set_xticks([])
            ax.set_yticks([])
    fs.suptitle(fig, f"{_heading(day, d)}: Rapthor, first and last self-calibration round (RA/Dec, Jy/beam)")
    fig.savefig(out, dpi=recipe()["figures"]["dpi"])
    plt.close(fig)
    rr = recipe()["rapthor"]
    return ("Rapthor", "Self-calibration rounds",
            f"Rapthor phase-only self-calibration in one direction ({rr['strategy']}), one run per coarse channel, "
            "starting from the raw visibilities (Birli DATA, no calibrator solutions applied). Top: first round; bottom: last round.")


FIGS = [
    ("00_data_dynspec", fig_dynspec),
    ("10_casa_bandpass", fig_casa_bandpass),
    ("11_casa_selfcheck", lambda r, day, d, o: _selfcheck(r, day, d, o, "casa", "CASA")),
    ("12_casa_frame", fig_casa_frame),
    ("13_casa_mean", fig_casa_mean),
    ("20_pc_bcal", lambda r, day, d, o: fig_pc_solutions(r, day, d, o, "bcal")),
    ("21_pc_selfcheck", lambda r, day, d, o: _selfcheck(r, day, d, o, "paircars", "P-AIRCARS")),
    ("22_pc_gcal", lambda r, day, d, o: fig_pc_solutions(r, day, d, o, "gcal")),
    ("23_pc_noself", lambda r, day, d, o: fig_pc_maps(r, day, d, o, "noself")),
    ("24_pc_self", lambda r, day, d, o: fig_pc_maps(r, day, d, o, "self")),
    ("30_rapthor", fig_rapthor),
]


def main(argv: list[str] | None = None) -> int:
    a = argv or sys.argv[1:]
    root, obsid = Path(a[0]), a[1]
    day = next(x for x in load_catalogue() if x.obsid == obsid)
    d = read_json(root / obsid / "derive.json")
    figdir = root / obsid / "figs"
    figdir.mkdir(parents=True, exist_ok=True)
    index = []
    done = read_json(figdir / "index.json").get("figures", [])
    have_dyn = any(e.get("file", "").startswith("00_") and not e.get("error") for e in done)
    for name, fn in FIGS:
        if name.startswith("00_") and have_dyn:
            index.append(next(e for e in done if e.get("file", "").startswith("00_")))
            continue
        out = figdir / f"{name}.png"
        try:
            res = fn(root, day, d, out)
            if res:
                col, step, lede = res
                index.append({"file": out.name, "column": col, "step": step, "lede": lede})
        except Exception as e:  # noqa: BLE001
            index.append({"file": out.name, "error": f"{type(e).__name__}: {e}"})
            traceback.print_exc()
    write_json(figdir / "index.json", {"obsid": obsid, "recipe": recipe()["version"], "figures": index})
    print(f"FIGS_OK {obsid} {sum(1 for e in index if not e.get('error'))} figures, "
          f"{sum(1 for e in index if e.get('error'))} errors")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
