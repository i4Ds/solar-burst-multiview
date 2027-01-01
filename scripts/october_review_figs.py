#!/usr/bin/env python3
"""Figures of the October 2026 board review (docs/deepdive-bursts-october2026.md).

    python scripts/october_review_figs.py

Reads what scripts/october_review.py measures; writes figures/active/october_review/NN_*.png.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import Circle, Ellipse  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import october_review as orv  # noqa: E402

FIG, DATA, BOARD, stamp = orv.FIG, orv.DATA, orv.BOARD, orv.stamp

# Verdicts (this review, 1 Jan 2027). keep / caveat / redo; composites follow their parts.
VERDICTS = json.load(open(Path(__file__).resolve().parents[1] / "configs" / "active" / "october_review_verdicts.json"))


def save(fig, name, dpi):
    """PNG for the chat, SVG (real text, images embedded) for the report."""
    fig.savefig(FIG / f"{name}.png", dpi=dpi)
    fig.savefig(FIG / f"{name}.svg")


def short(name):
    s = name.replace("_peak4s", " 4 s").replace("_s2_full", " 2 s series").replace("_s2burst", " 2 s burst")
    return s.replace("_ch", " ch ").replace("_allch_s2", " all ch 2 s").replace("-158_drift_h", "→158 drift")


def vcol(name):
    return orv.VCOL[VERDICTS.get(name, {}).get("verdict", "none")]


def quiet_refs():
    out = []
    for f in sorted((DATA / "quiet").glob("*.metrics.json")):
        d = json.load(open(f))
        p = d["paircars"]
        for ch in ("127", "120"):
            if ch in p and "peak_mk" in p[ch].get("self", {}):
                out.append((f.name[:10], ch, p[ch]["self"]["peak_mk"] * 1e6))
                break
    return out


# ------------------------------------------------------------------ 01 contact sheet

def fig_contact(rows):
    n = len(rows)
    nc = 6
    nr = int(np.ceil(n / nc))
    fig, axs = plt.subplots(nr, nc, figsize=(nc * 2.6, nr * 2.75))
    for ax, r in zip(axs.flat, rows):
        ax.set_xticks([]); ax.set_yticks([])
        for s in ax.spines.values():
            s.set_edgecolor(vcol(r["product"])); s.set_linewidth(3)
        ax.set_title(short(r["product"]), fontsize=7.5)
        if r.get("_img") is None:
            txt = ("failed: imaging stopped\n(uv-taper error)" if r["state"] == "failed" else
                   "composite of the\nchannel products" if r["composite"] else "no map")
            ax.text(0.5, 0.5, txt, ha="center", va="center", fontsize=8, transform=ax.transAxes)
            ax.set_facecolor("#f4f4f4")
            continue
        d, x, y, rsun = r["_img"]
        m = r["map"]
        sel_x = (x > -2200) & (x < 2200)
        sel_y = (y > -2200) & (y < 2200)
        sub = d[np.ix_(sel_y, sel_x)]
        ax.imshow(sub, origin="lower", cmap="inferno", vmin=0, vmax=m["peak"],
                  extent=[x[sel_x][0], x[sel_x][-1], y[sel_y][0], y[sel_y][-1]])
        ax.add_patch(Circle((0, 0), rsun, fill=False, color="w", lw=0.6))
        ax.add_patch(Ellipse((-1700, -1700), m["bmin"], m["bmaj"], angle=m["bpa"], fill=False, color="c", lw=0.8))
        ax.plot(m["x"], m["y"], "c+", ms=6)
        ax.text(0.03, 0.97, f"{m['mhz']:.0f} MHz  {m['t'][11:19]}\nS/N {m['snr']:.0f}  {m['tb'] / 1e6:.0f} MK",
                transform=ax.transAxes, va="top", fontsize=6.5, color="w")
        ax.set_xlim(-2200, 2200); ax.set_ylim(-2200, 2200)
    for ax in list(axs.flat)[n:]:
        ax.axis("off")
    fig.suptitle("The 36 October 2026 board products: Stokes I at the imaged peak, ±2200″, linear 0 to peak. "
                 "Frame: green keep, yellow caveat, red redo. + brightest point, cyan ellipse the beam", fontsize=9)
    fig.tight_layout(rect=(0, 0.01, 1, 0.97))
    stamp(fig, "maps: P-AIRCARS pbcor_hpcs on calculon, Oct 2026")
    save(fig, "01_contact", 110)
    plt.close(fig)


# ------------------------------------------------------------------ 02 provenance matrix

def fig_provenance(rows):
    cols = ["target MS:\nAOFlagger off", "calibrator MS:\nAOFlagger off", "P-AIRCARS\n3.0.7 + 4 patches",
            "run finished", "attempts", "maps still\non calculon"]
    fig, ax = plt.subplots(figsize=(10, 0.27 * len(rows) + 1.6))
    for i, r in enumerate(rows):
        yy = len(rows) - 1 - i
        ao = r["aoflagger"]
        t = [v["no_rfi"] for v in ao.values() if v["kind"] == "target"]
        c = [v["no_rfi"] for v in ao.values() if v["kind"] == "cal"]
        run = r["run"]
        maps = sum(r["maps_exist_now"].values()) if r["maps_exist_now"] else 0
        cells = [
            ("yes" if t and all(t) else "NO" if t else "–", "g" if t and all(t) else "r" if t else "n"),
            ("yes" if c and all(c) else "NO (job 929914)" if c else "–", "g" if c and all(c) else "r" if c else "n"),
            ("yes" if run.get("n_runs") else "–", "g" if run.get("n_runs") else "n"),
            ("yes" if run.get("n_ok") else ("FAILED" if run.get("n_runs") else "–"),
             "g" if run.get("n_ok") else "r" if run.get("n_runs") else "n"),
            (f"{run.get('n_ok', 0)} of {run.get('n_runs', 0)}" if run.get("n_runs") else "–",
             "g" if run.get("n_runs", 0) == 1 and run.get("n_ok") else "y" if run.get("n_ok") else "n"),
            (f"{maps}" if run.get("n_runs") else "–", "g" if maps else "r" if run.get("n_runs") else "n"),
        ]
        col = {"g": "#c8e6c9", "r": "#ffcdd2", "y": "#fff9c4", "n": "#eeeeee"}
        for j, (txt, k) in enumerate(cells):
            ax.add_patch(plt.Rectangle((j, yy), 1, 1, color=col[k], ec="w"))
            ax.text(j + 0.5, yy + 0.5, txt, ha="center", va="center", fontsize=7)
        ax.text(-0.05, yy + 0.5, short(r["product"]), ha="right", va="center", fontsize=7.5)
    ax.set_xlim(0, len(cols)); ax.set_ylim(0, len(rows))
    ax.set_xticks(np.arange(len(cols)) + 0.5); ax.set_xticklabels(cols, fontsize=8)
    ax.xaxis.tick_top(); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title("What each product was made with (MS HISTORY: Birli command line; P-AIRCARS run logs)", fontsize=9, pad=34)
    fig.tight_layout()
    stamp(fig)
    save(fig, "02_provenance", 120)
    plt.close(fig)


# ------------------------------------------------------------------ 03 calibration

def fig_calibration(rows):
    rr = [r for r in rows if r["run"].get("n_runs")]
    names = [short(r["product"]) for r in rr]
    yy = np.arange(len(rr))[::-1]
    fig, axs = plt.subplots(1, 4, figsize=(14, 0.26 * len(rr) + 1.8), sharey=True)
    gap = [abs(r["cal_dt_h"] or np.nan) for r in rr]
    axs[0].barh(yy, gap, color=[vcol(r["product"]) for r in rr])
    axs[0].set_xlabel("calibrator to target (h)")
    st = lambda k: [r["flags"].get(k, {}).get("total") or np.nan for r in rr]
    for off, k, lab, c in ((0.3, "cal0", "calibrator, first flagging", "#1f77b4"),
                           (0.1, "cal1", "calibrator, after bandpass round 1", "#ff7f0e"),
                           (-0.1, "cal2", "calibrator, after round 2", "#9467bd"), (-0.3, "tgt", "Sun, final", "#424242")):
        axs[1].barh(yy + off, st(k), 0.2, label=lab, color=c)
    axs[1].set_xlabel("data flagged (%)"); axs[1].legend(fontsize=6.5, loc="upper right")
    axs[1].set_ylim(-1, len(rr) + 1.8)
    dead = [100 * r["flags"].get("tgt", {}).get("dead", np.nan) / max(r["flags"].get("tgt", {}).get("n_tiles", 1), 1)
            for r in rr]
    axs[2].barh(yy, dead, color="#607d8b")
    axs[2].set_xlabel("Sun: tiles flagged completely (%)")
    dr = [r["run"].get("selfcal_final_dr") or np.nan for r in rr]
    axs[3].barh(yy, dr, color=[vcol(r["product"]) for r in rr])
    axs[3].set_xscale("log"); axs[3].set_xlabel("self-calibration: final dynamic range")
    axs[3].axvline(200, color="k", ls=":", lw=0.8)
    axs[0].set_yticks(yy); axs[0].set_yticklabels(names, fontsize=7)
    for ax in axs:
        ax.grid(axis="x", alpha=0.3)
    fig.suptitle("Calibration of each product (P-AIRCARS flag summaries and self-calibration logs). "
                 "Bar colour: verdict", fontsize=9)
    fig.tight_layout(rect=(0, 0.01, 1, 0.97))
    stamp(fig)
    save(fig, "03_calibration", 120)
    plt.close(fig)


# ------------------------------------------------------------------ 04 self-cal rounds

def fig_selfcal(rows):
    fig, ax = plt.subplots(figsize=(9, 5))
    seen = set()
    for r in rows:
        drs = r["run"].get("selfcal_dr") or []
        key = tuple(drs)
        if not drs or key in seen:
            continue
        seen.add(key)
        ax.plot(range(1, len(drs) + 1), drs, "-o", ms=3, color=vcol(r["product"]), alpha=0.8)
        ax.text(len(drs) + 0.15, drs[-1], short(r["product"]).split(" ")[0] + " ch " + str(r["ch"]), fontsize=6.5,
                va="center", color=vcol(r["product"]))
    ax.set_yscale("log"); ax.set_xlabel("self-calibration round"); ax.set_ylabel("image dynamic range (peak / rms)")
    ax.set_title("Self-calibration rounds of each run (P-AIRCARS selfcal_*_int.log). Colour: verdict", fontsize=9)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    stamp(fig)
    save(fig, "04_selfcal_rounds", 120)
    plt.close(fig)


# ------------------------------------------------------------------ 05 AIA overlays (the board's)

def fig_aia(rows):
    from PIL import Image
    pick = {}
    for r in rows:
        f = BOARD / "img" / f"{r['product']}_euv.png"
        if f.exists() and r.get("_img") is not None and r["sun"] not in pick:
            pick[r["sun"]] = (r, f)
    if "1449551392" in pick:
        r152 = [r for r in rows if r["product"] == "1449551392_ch152_s2_full"]
        if r152:
            pick["1449551392"] = (r152[0], BOARD / "img" / "1449551392_ch152_s2_full_euv.png")
    items = sorted(pick.values(), key=lambda t: t[0]["sun"])
    nc = 5
    nr = int(np.ceil(len(items) / nc))
    fig, axs = plt.subplots(nr, nc, figsize=(nc * 3.2, nr * 3.25))
    for ax, (r, f) in zip(axs.flat, items):
        im = Image.open(f)
        w, h = im.size
        ax.imshow(im.crop((int(0.11 * w), int(0.06 * h), int(0.96 * w), int(0.93 * h))))
        ax.set_xticks([]); ax.set_yticks([])
        for s in ax.spines.values():
            s.set_edgecolor(vcol(r["product"])); s.set_linewidth(3)
        st = next((s for s in r["stix"] if s.get("hpc_x")), None)
        extra = f"\nSTIX flare at ({float(st['hpc_x']):.0f}″, {float(st['hpc_y']):.0f}″)" if st else ""
        ax.set_title(f"{r['date']} {short(r['product'])}{extra}", fontsize=7)
    for ax in list(axs.flat)[len(items):]:
        ax.axis("off")
    fig.suptitle("Radio source (cyan contours, 30/50/70/90 % of peak) on AIA 193 Å, one per observation. "
                 "Overlays made by the image board, 22–26 Oct 2026; frame colour: verdict", fontsize=9)
    fig.tight_layout(rect=(0, 0.01, 1, 0.97))
    stamp(fig, "AIA overlays: ~/mwa-board/img/*_euv.png (Oct 2026)")
    save(fig, "05_aia193", 110)
    plt.close(fig)


# ------------------------------------------------------------------ 06 brightness

def fig_brightness(rows):
    rr = [r for r in rows if r["map"]]
    fig, ax = plt.subplots(figsize=(11, 4.8))
    dates = [dt.date.fromisoformat(r["date"]) for r in rr]
    tb = [r["map"]["tb"] for r in rr]
    ax.scatter(dates, tb, c=[vcol(r["product"]) for r in rr], s=30, zorder=3, edgecolor="k", lw=0.4)
    for d, t, r in zip(dates, tb, rr):
        if r["ch"] in ("127", "128", "129", "125", "140") or "ch97" in r["product"] or "ch138" in r["product"]:
            ax.annotate(short(r["product"]).split(" 4 s")[0].split(" 2 s")[0], (d, t), fontsize=6, xytext=(3, 2),
                        textcoords="offset points")
    for obs, ch, t in quiet_refs():
        d = orv.gps2utc(obs).date()
        ax.scatter([d], [t], marker="s", color="#1565c0", s=40, zorder=4)
        ax.annotate(f"quiet-Sun day {d:%-d %b %Y}\nch {ch} peak", (d, t), fontsize=6.5, color="#1565c0",
                    xytext=(4, -12), textcoords="offset points")
    ax.set_yscale("log"); ax.set_ylabel("peak brightness temperature (K, Rayleigh-Jeans, from beam)")
    ax.set_title("Burst peaks (circles, colour: verdict) against the quiet-Sun pipeline's peak on nearby days (blue squares)",
                 fontsize=9)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    stamp(fig, "quiet: calculon /scratch/.../qs/<obsid>/metrics.json")
    save(fig, "06_brightness", 120)
    plt.close(fig)


# ------------------------------------------------------------------ 07 timing

def fig_timing(rows, board):
    bp = {p["product"]: p for p in board["products"]}
    rr = [r for r in rows if r["timing"] and not r["composite"]]
    nc = 4
    nr = int(np.ceil(len(rr) / nc))
    fig, axs = plt.subplots(nr, nc, figsize=(nc * 3.6, nr * 1.9))
    for ax, r in zip(axs.flat, rr):
        p = bp[r["product"]]
        lc = p["lc"]
        t = np.array(lc["t0"]) + np.arange(len(lc["y"])) * lc["dt"]
        a, b = r["timing"]["win"]
        t0 = a
        ax.plot(t - t0, lc["y"], lw=0.6, color="k")
        ax.axvspan(0, b - a, color=vcol(r["product"]), alpha=0.5)
        if "t_ecal" in r["timing"]:
            ax.axvline(r["timing"]["t_ecal"] - t0, color="#1565c0", ls="--", lw=0.8)
        ax.axvline(r["timing"]["t_lcmax"] - t0, color="m", ls=":", lw=0.9)
        ax.set_title(short(r["product"]), fontsize=7)
        ax.tick_params(labelsize=6)
        ax.set_yscale("log")
    for ax in list(axs.flat)[len(rr):]:
        ax.axis("off")
    fig.suptitle("Timing: the MWA light curve of the imaged channel (board, 0.25 s, relative to its median) and the imaged "
                 "window (shaded). Blue dashed: e-Callisto peak; magenta dotted: light-curve maximum. x: s from window start",
                 fontsize=8.5)
    fig.tight_layout(rect=(0, 0.01, 1, 0.965))
    stamp(fig, "light curves: ~/mwa-board/board.json (Oct 2026)")
    save(fig, "07_timing", 110)
    plt.close(fig)


# ------------------------------------------------------------------ 08 artefacts

def fig_artefacts(rows):
    rr = [r for r in rows if r["map"]]
    yy = np.arange(len(rr))[::-1]
    fig, axs = plt.subplots(1, 4, figsize=(14, 0.26 * len(rr) + 1.8), sharey=True)
    m = [r["map"] for r in rr]
    axs[0].barh(yy, [x["snr"] for x in m], color=[vcol(r["product"]) for r in rr]); axs[0].set_xscale("log")
    axs[0].set_xlabel("peak / off-Sun rms"); axs[0].axvline(100, color="k", ls=":", lw=0.8)
    axs[1].barh(yy, [-100 * x["neg_ratio"] for x in m], color="#5c6bc0")
    axs[1].set_xlabel("deepest negative within 3 R☉ (% of peak)")
    axs[2].barh(yy, [100 * x["far_ratio"] for x in m], color="#8d6e63")
    axs[2].set_xlabel("brightest point 2–7 R☉ (% of peak)")
    axs[3].barh(yy, [x["bmaj"] for x in m], 0.4, label="major", color="#26a69a")
    axs[3].barh(yy - 0.4, [x["bmin"] for x in m], 0.4, label="minor", color="#80cbc4")
    axs[3].set_xscale("log"); axs[3].set_xlabel("beam (arcsec)"); axs[3].legend(fontsize=7)
    axs[0].set_yticks(yy); axs[0].set_yticklabels([short(r["product"]) for r in rr], fontsize=7)
    for ax in axs:
        ax.grid(axis="x", alpha=0.3)
    fig.suptitle("Image quality from the maps themselves (Stokes I, primary-beam corrected, 6° field)", fontsize=9)
    fig.tight_layout(rect=(0, 0.01, 1, 0.97))
    stamp(fig)
    save(fig, "08_artefacts", 120)
    plt.close(fig)


# ------------------------------------------------------------------ 09 12 Dec 2025 channel series

def fig_dec12(rows):
    from PIL import Image
    rr = sorted([r for r in rows if r["product"].startswith("1449551392_ch") and r["product"].endswith("s2_full") and r["map"]],
                key=lambda r: r["map"]["mhz"])
    fig, axs = plt.subplots(3, 4, figsize=(13, 10))
    ax = axs.flat[0]
    im = Image.open(BOARD / "img" / "1449551392_ch152_s2_full_euv.png")
    w, h = im.size
    ax.imshow(im.crop((int(0.11 * w), int(0.06 * h), int(0.96 * w), int(0.93 * h))))
    ax.set_xticks([]); ax.set_yticks([])
    ax.set_title("AIA 193 Å with 194 MHz at its peak\n(board overlay, Oct 2026)", fontsize=8)
    for ax, r in zip(list(axs.flat)[1:], rr):
        d, x, y, rsun = r["_img"]
        m = r["map"]
        ax.imshow(d, origin="lower", cmap="jet", vmin=0, vmax=m["peak"], extent=[x[0], x[-1], y[0], y[-1]])
        ax.add_patch(Circle((0, 0), rsun, fill=False, color="w", lw=0.8))
        ax.add_patch(Ellipse((-1600, -1600), m["bmin"], m["bmaj"], angle=m["bpa"], fill=False, color="w", lw=0.8))
        ax.plot(898.6, -337.3, "wx", ms=7)
        ax.set_xlim(-2000, 2000); ax.set_ylim(-2000, 2000)
        ax.set_title(f"ch {r['ch']}, {m['mhz']:.1f} MHz, {m['t'][11:21]}\nS/N {m['snr']:.0f}, self-cal DR "
                     f"{r['run'].get('selfcal_final_dr') or 0:.0f}", fontsize=8, color=vcol(r["product"]))
        ax.tick_params(labelsize=6)
    fig.suptitle("12 Dec 2025 (1449551392): every imaged channel at its own 2 s peak, jet, linear 0 to peak. "
                 "White x: STIX M2 flare (899″, −337″). Title colour: verdict", fontsize=9)
    fig.tight_layout(rect=(0, 0.01, 1, 0.965))
    stamp(fig)
    save(fig, "09_dec12_channels", 110)
    plt.close(fig)


# ------------------------------------------------------------------ 10 the odd maps, full field

def fig_odd(rows):
    names = ["1387165944_ch127_peak4s", "1449551392_ch97_s2_full", "1449551392_ch132_s2_full",
             "1458877312_ch127_peak4s", "1419137056_ch127_peak4s", "1347594008_ch127_peak4s"]
    rr = {r["product"]: r for r in rows}
    fig, axs = plt.subplots(2, 3, figsize=(13, 8.8))
    for ax, n in zip(axs.flat, names):
        r = rr[n]
        d, x, y, rsun = r["_img"]
        m = r["map"]
        lim = max(abs(m["neg_ratio"]), 0.05) * m["peak"]
        ax.imshow(d, origin="lower", cmap="RdBu_r", vmin=-3 * lim, vmax=3 * lim, extent=[x[0], x[-1], y[0], y[-1]])
        ax.add_patch(Circle((0, 0), rsun, fill=False, color="k", lw=0.6))
        ax.add_patch(Circle((0, 0), 3 * rsun, fill=False, color="k", lw=0.4, ls=":"))
        ax.add_patch(Ellipse((-4500, -4500), m["bmin"], m["bmaj"], angle=m["bpa"], fill=False, color="g", lw=1))
        ax.set_xlim(-6000, 6000); ax.set_ylim(-6000, 6000)
        ax.set_title(f"{short(n)} ({r['date']})\nS/N {m['snr']:.0f}, negative {100 * m['neg_ratio']:.0f} %, "
                     f"beam {m['bmaj']:.0f}″×{m['bmin']:.0f}″", fontsize=8, color=vcol(n))
        ax.tick_params(labelsize=6)
    fig.suptitle("Full field (±6000″), colour scale ±3× the deepest negative: sidelobes and stripes. "
                 "Last panel: a clean map for comparison. Circles: limb and 3 R☉; green: beam", fontsize=9)
    fig.tight_layout(rect=(0, 0.01, 1, 0.96))
    stamp(fig)
    save(fig, "10_odd_maps", 110)
    plt.close(fig)


# ------------------------------------------------------------------ 11 30 Sep 2022: AOFlagger-on calibrator

def fig_sep30(rows):
    rr = {r["product"]: r for r in rows}
    a, b = rr["1348547272_ch116_s2burst"], rr["1348547272_ch125_peak4s"]
    fig, axs = plt.subplots(1, 3, figsize=(14, 4.8), gridspec_kw={"width_ratios": [1, 1, 1.3]})
    for ax, r in zip(axs[:2], (a, b)):
        d, x, y, rsun = r["_img"]
        m = r["map"]
        ax.imshow(d, origin="lower", cmap="inferno", vmin=0, vmax=m["peak"], extent=[x[0], x[-1], y[0], y[-1]])
        ax.add_patch(Circle((0, 0), rsun, fill=False, color="w", lw=0.6))
        ax.set_xlim(-2000, 2000); ax.set_ylim(-2000, 2000)
        cal = [v for v in r["aoflagger"].values() if v["kind"] == "cal"][0]
        ax.set_title(f"{short(r['product'])}, {m['mhz']:.1f} MHz, {m['t'][11:19]}\ncalibrator 1348574416: ASVO job "
                     f"{cal['asvo_job'] or '929914'}, AOFlagger {'off' if cal['no_rfi'] else 'ON'}", fontsize=8,
                     color=vcol(r["product"]))
        ax.tick_params(labelsize=6)
    axs[2].axis("off")
    import re as _re
    txt = ["product / MS                         ASVO job  --no-rfi  averaging"]
    for r in (a, b):
        for ms, v in r["aoflagger"].items():
            t = _re.search(r"--avg-time-res (\S+)", v["cli"]); f = _re.search(r"--avg-freq-res (\S+)", v["cli"])
            txt.append(f"{short(r['product'])[11:]:<14s} {ms:<22s} {v['asvo_job'] or 'calculon':>8s}  "
                       f"{'yes' if v['no_rfi'] else 'NO':>8s}  {(t.group(1) + ' s') if t else 'none'}, {(f.group(1) + ' kHz') if f else '-'}")
    axs[2].text(0, 0.9, "\n".join(txt), va="top", fontsize=7.5, family="monospace")
    axs[2].set_title("Birli command line in each MS's HISTORY table", fontsize=8)
    fig.suptitle("30 Sep 2022: the 2 s burst product used a calibrator converted with AOFlagger on; the 4 s product of "
                 "26 Oct used a new conversion without it", fontsize=9)
    fig.tight_layout(rect=(0, 0.01, 1, 0.94))
    stamp(fig)
    save(fig, "11_sep30_aoflagger", 110)
    plt.close(fig)


def main():
    rows, board, events = orv.main()
    fig_contact(rows)
    fig_provenance(rows)
    fig_calibration(rows)
    fig_selfcal(rows)
    fig_aia(rows)
    fig_brightness(rows)
    fig_timing(rows, board)
    fig_artefacts(rows)
    fig_dec12(rows)
    fig_odd(rows)
    fig_sep30(rows)
    fig_bandpass(rows)
    fig_bandpass_pair()
    print("figures in", FIG)



# ------------------------------------------------------------------ 12 calibrator bandpasses (P-AIRCARS' own plots)

def fig_bandpass(rows):
    """Top-left panel (first tile) of every calibrator bandpass-amplitude plot, one per calibrator and channel."""
    import pymupdf
    seen, items = set(), []
    for r in rows:
        pdfs = sorted((DATA / r["product"]).glob("calibrators__*_bcal_freqs_vs_amp.pdf"))
        if not pdfs:
            continue
        key = (pdfs[0].name, r["ch"])
        if key in seen:
            continue
        seen.add(key)
        items.append((r, pdfs[0]))
    nc = 6
    nr = int(np.ceil(len(items) / nc))
    fig, axs = plt.subplots(nr, nc, figsize=(nc * 2.9, nr * 2.2))
    for ax, (r, pdf) in zip(axs.flat, items):
        page = pymupdf.open(pdf)[0]
        pix = page.get_pixmap(dpi=80, clip=pymupdf.Rect(0, 30, 760, 345))
        img = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, pix.n)
        ax.imshow(img)
        ax.set_xticks([]); ax.set_yticks([])
        for s in ax.spines.values():
            s.set_edgecolor(vcol(r["product"])); s.set_linewidth(2.5)
        ax.set_title(f"cal {pdf.name.split('__')[1][:10]} ({r['cal_src']}) for {r['sun']} ch {r['ch']}", fontsize=6.5)
    for ax in list(axs.flat)[len(items):]:
        ax.axis("off")
    fig.suptitle("Calibrator bandpass amplitude, first two tiles, as P-AIRCARS plotted it (calibrators/diagnostic_plots/*_bcal_freqs_vs_amp.pdf, "
                 "Oct 2026). Red X pol, black Y pol; frame: verdict of the product", fontsize=8.5)
    fig.tight_layout(rect=(0, 0.01, 1, 0.965))
    stamp(fig, "P-AIRCARS plots from Oct 2026")
    save(fig, "12_bandpass", 110)
    plt.close(fig)


def fig_bandpass_pair():
    """21 Dec 2023's calibrator bandpass next to a normal one (P-AIRCARS' own plot, first page: 9 tiles)."""
    import pymupdf
    pairs = [("1387165944_ch127_peak4s", "calibrators__1387139416_bcal_freqs_vs_amp.pdf",
              "HydA 1387139416, calibrator of 21 Dec 2023 (1387165944): gains 10–20, drop at 162.7 MHz"),
             ("1347594008_ch127_peak4s", "calibrators__1347571816_bcal_freqs_vs_amp.pdf",
              "PKS0408-65 1347571816, calibrator of 19 Sep 2022 (1347594008): flat, about 0.8")]
    fig, axs = plt.subplots(1, 2, figsize=(15, 5.6))
    for ax, (prod, pdf, title) in zip(axs, pairs):
        page = pymupdf.open(DATA / prod / pdf)[0]
        pix = page.get_pixmap(dpi=70)
        ax.imshow(np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, pix.n))
        ax.axis("off")
        ax.set_title(title, fontsize=9, color=vcol(prod))
    fig.suptitle("Calibrator bandpass amplitude per tile, ch 127, as P-AIRCARS plotted it in October 2026", fontsize=9.5)
    fig.tight_layout(rect=(0, 0.01, 1, 0.95))
    stamp(fig, "P-AIRCARS plots from Oct 2026")
    save(fig, "13_bandpass_hyda", 110)
    plt.close(fig)


if __name__ == "__main__":
    main()
