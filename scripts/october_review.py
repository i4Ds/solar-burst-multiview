#!/usr/bin/env python3
"""Review of the October 2026 MWA Image Board (36 products): measurements and figures.

Inputs (read only):
  data/october_review/<product>/facts.json, maps_*/ *.fits, *.pdf
        from scripts/calculon/october_review/collect.py (sbatch on calculon, 1 Jan 2027)
  ~/mwa-board/board.json      the board (products, events, MWA light curves)
  configs/active/active_joint.json   GOES, STIX, e-Callisto per observation
  data/october_review/quiet/<obsid>.metrics.json  quiet-Sun days (calculon /scratch/.../qs/<obsid>)

Outputs:
  figures/active/october_review/*.png   one figure per check, each dated
  figures/active/october_review/review.csv, review.json   one row per product

    python scripts/october_review.py
"""
from __future__ import annotations

import csv
import datetime as dt
import glob
import json
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from astropy.io import fits  # noqa: E402
from scipy import ndimage  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
DATA = REPO / "data" / "october_review"
if not DATA.exists():  # worktrees share the main checkout's data
    DATA = Path.home() / "Projects" / "solar-burst-multiview" / "data" / "october_review"
FIG = REPO / "figures" / "active" / "october_review"
BOARD = Path.home() / "mwa-board"
TODAY = dt.date.today().strftime("%-d %b %Y")
GPS0 = dt.datetime(1980, 1, 6)
LEAP = 18  # GPS - UTC since 2017 (only used for obsid -> date, good to the minute)

# verdicts are set in VERDICTS below after the checks; colours for figures
VCOL = {"keep": "#2e7d32", "caveat": "#f9a825", "redo": "#c62828", "none": "#757575"}


def stamp(fig, text=""):
    fig.text(0.995, 0.004, f"made {TODAY}{' · ' + text if text else ''} · scripts/october_review.py",
             ha="right", va="bottom", fontsize=7, color="#555")


def gps2utc(g):
    return GPS0 + dt.timedelta(seconds=int(g) - LEAP)


# ------------------------------------------------------------------ measurements

def map_metrics(f):
    h = fits.getheader(f)
    d = fits.getdata(f)[0, 0].astype(float)
    ny, nx = d.shape
    x = (np.arange(nx) + 1 - h["CRPIX1"]) * h["CDELT1"] + h["CRVAL1"]
    y = (np.arange(ny) + 1 - h["CRPIX2"]) * h["CDELT2"] + h["CRVAL2"]
    X, Y = np.meshgrid(x, y)
    rsun = np.degrees(np.arctan(h["RSUN_REF"] / h["DSUN_OBS"])) * 3600
    R = np.hypot(X, Y) / rsun
    good = np.isfinite(d)
    iy, ix = np.unravel_index(np.nanargmax(np.where(R < 3, d, -np.inf)), d.shape)
    peak = d[iy, ix]
    off = d[(R > 3) & (R < 7) & good]
    rms = 1.4826 * np.nanmedian(np.abs(off - np.nanmedian(off)))
    bmaj, bmin = h["BMAJ"] * 3600, h["BMIN"] * 3600
    lam = 299792458.0 / h["CRVAL3"]
    omega = np.pi / (4 * np.log(2)) * np.radians(bmaj / 3600) * np.radians(bmin / 3600)
    tb = peak * 1e-26 * lam ** 2 / (2 * 1.380649e-23 * omega)
    near = (R < 3) & good
    neg = np.nanmin(d[near])
    out2 = (R > 2) & (R < 7) & good
    far_max = np.nanmax(d[out2])
    # components above 30 % of peak within 3 Rsun
    lab, n = ndimage.label(near & (d > 0.3 * peak))
    sizes = ndimage.sum(np.ones_like(d), lab, range(1, n + 1)) if n else []
    flux_in = np.nansum(np.where((R < 2) & (d > 3 * rms), d, 0))
    flux_out = np.nansum(np.where(out2 & (d > 3 * rms), d, 0))
    return dict(file=Path(f).name, t=h["DATE-OBS"], mhz=h["CRVAL3"] / 1e6, peak=peak, rms=rms, snr=peak / rms,
                x=float(X[iy, ix]), y=float(Y[iy, ix]), r=float(R[iy, ix]), bmaj=bmaj, bmin=bmin, bpa=h["BPA"],
                tb=tb, neg_ratio=neg / peak, far_ratio=far_max / peak, n_comp=int(n),
                comp_sizes=sorted(map(int, sizes), reverse=True)[:3], out_frac=flux_out / max(flux_in + flux_out, 1e-9),
                rsun=rsun, _d=d, _x=x, _y=y)


def log_lines(facts, key):
    out = []
    for r in facts.get("runs", []):
        for k, v in r.get("inner_logs", {}).items():
            if k.startswith(key):
                out += v
    return out


def run_metrics(facts):
    runs = facts.get("runs", [])
    good = [r for r in runs if r["result"] and "Successful" in r["result"][-1] and "Unsuccessful" not in r["result"][-1]]
    last = good[-1] if good else (runs[-1] if runs else None)
    m = {"n_runs": len(runs), "n_ok": len(good), "jobid": last["jobid"] if last else "",
         "command": last["command"][0] if last and last["command"] else "",
         "result": (last["result"][-1].strip() if last and last["result"] else "no result")}
    if not last:
        return m
    # a rerun reuses calibrator and self-cal tables of the earlier run in the same work dir: take each
    # step's log from the latest run (up to the one used) that ran that step
    lf, m["step_jobid"] = {}, {}
    for r in runs[:runs.index(last) + 1]:
        for k, v in r["inner_logs"].items():
            if v:
                lf[k] = v
                m["step_jobid"][k] = r["jobid"]
    sc = [l for k, v in lf.items() if k.startswith("selfcal_") and k.endswith("_int.log") for l in v]
    drs = [list(map(float, re.findall(r"\d+(?:\.\d+)?", l.split("dynamic ranges:")[1])))[-1]
           for l in sc if "dynamic ranges:" in l]
    m["selfcal_dr"] = drs
    m["selfcal_final_dr"] = drs[-1] if drs else None
    m["selfcal_converged"] = any("converged" in l for l in sc)
    tgt = [l for k, v in lf.items() if k.startswith("selfcal_target") for l in v]
    avg = [float(re.search(r"dynamic range: ([\d.]+)", l).group(1)) for l in tgt if "Average intensity" in l]
    fail = [int(re.search(r"self-calibration: (\d+)", l).group(1)) for l in tgt if "Total failed intensity" in l]
    m["selfcal_avg_dr"] = avg[-1] if avg else None
    m["selfcal_failed"] = fail[-1] if fail else None
    for key, name in (("flagging_cal", "bad_cal"), ("flagging_target", "bad_tgt")):
        ls = [l for k, v in lf.items() if k.startswith(key) for l in v if "Bad antennas:" in l]
        m[name] = ls[-1].split("Bad antennas:")[1].strip(" .").split(",") if ls else []
    bc = [l for k, v in lf.items() if k.startswith("basic_cal") for l in v if "Total calibration rounds" in l]
    m["cal_rounds"] = int(bc[-1].split(":")[-1]) if bc else None
    m["warnings"] = sorted({re.sub(r"^.*? - ", "", w)[:160] for w in last["warnings"]
                            if not re.search(r"threads|remote|Remote|Internet", w)})
    return m


def flag_metrics(facts):
    out = {}
    for s in facts.get("flag_summaries", []):
        name = Path(s["file"]).name
        kind = "tgt" if name.startswith("target") else ("cal2" if "calflag_2" in name else
                                                           "cal1" if "calflag_1" in name else "cal0")
        ant = s.get("antenna", {})
        arr = list(s.get("array", {}).values())
        out[kind] = {"total": arr[0] if arr else None, "n_tiles": len(ant),
                     "dead": sum(v >= 99.9 for v in ant.values())}
    return out


def aoflagger(facts):
    """Per MS: Birli --no-rfi or not, from the MS HISTORY (CLI_COMMAND)."""
    res = {}
    for ms, v in facts.get("ms_history", {}).items():
        cli = " ".join(str(r.get("CLI_COMMAND")) for r in v["history"] if r.get("CLI_COMMAND"))
        job = re.search(r"jobs/(\d+)/", cli)
        kind = "target" if "0.25s" in ms or Path(ms).name.startswith(facts["product"].split("_")[0]) else "cal"
        res[Path(ms).name] = {"kind": kind, "no_rfi": "--no-rfi" in cli if cli else None,
                              "asvo_job": job.group(1) if job else "", "cli": cli[:300]}
    return res


def timing(p, ev):
    lc = p.get("lc")
    tr = p.get("trange", "")
    if not lc or "~" not in tr:
        return {}
    t = np.array(lc["t0"]) + np.arange(len(lc["y"])) * lc["dt"]
    y = np.array(lc["y"], float)
    a, b = [dt.datetime.strptime(s, "%Y/%m/%d/%H:%M:%S").replace(tzinfo=dt.timezone.utc).timestamp() for s in tr.split("~")]
    imax = int(np.nanargmax(y))
    inwin = (t >= a) & (t <= b)
    res = {"t_lcmax": t[imax], "win": (a, b), "lc_max": y[imax], "in_window_max": float(np.nanmax(y[inwin])) if inwin.any() else None,
           "lcmax_in_window": bool(a <= t[imax] <= b)}
    te = ev.get("t_peak_ecallisto")
    if te:
        res["t_ecal"] = dt.datetime.strptime(te, "%Y-%m-%d %H:%M:%S").replace(tzinfo=dt.timezone.utc).timestamp()
    return res


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    board = json.load(open(BOARD / "board.json"))
    events = {e["sun"]: e for e in board["events"]}
    joint = json.load(open(REPO / "configs" / "active" / "active_joint.json"))
    rows = []
    for p in board["products"]:
        name = p["product"]
        fj = DATA / name / "facts.json"
        facts = json.load(open(fj)) if fj.exists() else {"product": name}
        reg = facts.get("registry", {})
        row = {"product": name, "sun": p["sun"], "ch": p.get("ch") or reg.get("ch"), "date": events.get(p["sun"], {}).get("date"),
               "tres": p.get("tres") or reg.get("tres"), "trange": p.get("trange"), "cal": p.get("cal") or reg.get("cal"),
               "cal_src": p.get("calibration", {}).get("source"), "label": p.get("label"),
               "burst_type": events.get(p["sun"], {}).get("burst_type"), "state": p.get("state"),
               "composite": bool(reg.get("parts"))}
        try:
            row["cal_dt_h"] = (int(p["sun"]) - int(row["cal"])) / 3600
        except (TypeError, ValueError):
            row["cal_dt_h"] = None
        row["run"] = run_metrics(facts)
        row["flags"] = flag_metrics(facts)
        row["aoflagger"] = aoflagger(facts)
        row["maps_exist_now"] = {k: v["n_hpc"] for k, v in facts.get("imagedirs", {}).items()}
        row["n_attempts"] = len(p.get("attempts", []))
        maps = sorted(glob.glob(str(DATA / name / "maps_*" / "*.fits")))
        row["map"] = None
        if maps:
            # peak products: the one map; series: the copied peak frame
            mm = map_metrics(maps[0])
            row["map"] = {k: v for k, v in mm.items() if not k.startswith("_")}
            row["_img"] = (mm["_d"], mm["_x"], mm["_y"], mm["rsun"])
        row["timing"] = timing(p, events.get(p["sun"], {}))
        j = joint.get(p["sun"], {})
        row["stix"] = j.get("stix", [])
        row["ecal"] = j.get("ecal", [])
        row["goes"] = j.get("goes", [])
        rows.append(row)
    json.dump([{k: v for k, v in r.items() if not k.startswith("_")} for r in rows],
              open(FIG / "review.json", "w"), indent=1, default=str)
    return rows, board, events


if __name__ == "__main__":
    rows, board, events = main()
    for r in rows:
        m = r["map"] or {}
        ao = "".join(("n" if v["no_rfi"] else "A" if v["no_rfi"] is False else "?") for v in r["aoflagger"].values())
        print(f"{r['product']:32s} {ao:4s} runs {r['run']['n_ok']}/{r['run']['n_runs']} "
              f"DR {r['run'].get('selfcal_avg_dr')} fail {r['run'].get('selfcal_failed')} "
              f"badcal {len(r['run'].get('bad_cal', []))} badtgt {len(r['run'].get('bad_tgt', []))} "
              f"flags {json.dumps({k: (round(v['total'] or 0), v['dead'], v['n_tiles']) for k, v in r['flags'].items()})} "
              f"cal_dt {r['cal_dt_h'] and round(r['cal_dt_h'], 1)} "
              f"snr {m.get('snr') and round(m['snr'])} r {m.get('r') and round(m['r'], 2)} "
              f"tb {m.get('tb') and '%.2g' % m['tb']} beam {m.get('bmaj') and round(m['bmaj'])}x{m.get('bmin') and round(m['bmin'])} "
              f"neg {m.get('neg_ratio') and round(m['neg_ratio'], 2)} far {m.get('far_ratio') and round(m['far_ratio'], 2)} "
              f"ncomp {m.get('n_comp')} {m.get('comp_sizes')} out {m.get('out_frac') and round(m['out_frac'], 2)} "
              f"lcmax_in {r['timing'].get('lcmax_in_window')}")


def summary_table(rows=None):
    """Markdown table of all products with the verdicts (configs/active/october_review_verdicts.json)."""
    rows = rows or json.load(open(FIG / "review.json"))
    V = json.load(open(REPO / "configs" / "active" / "october_review_verdicts.json"))
    out = ["| # | product | date, type | MHz, window (UTC) | calibrator | AOFlagger off | S/N | self-cal DR | peak T_B (MK) | verdict | why | the redo should watch |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for i, r in enumerate(rows, 1):
        m = r.get("map") or {}
        ao = r["aoflagger"]
        t = all(v["no_rfi"] for v in ao.values() if v["kind"] == "target") if ao else None
        c = all(v["no_rfi"] for v in ao.values() if v["kind"] == "cal") if ao else None
        aot = "–" if t is None else ("yes" if t and c else "target yes, **calibrator NO**" if t else "**NO**")
        tr = (r.get("trange") or "").replace("/", "-")
        win = f"{tr[11:19]}–{tr.split('~')[1][11:19]}" if "~" in tr else ""
        v = V.get(r["product"], {})
        dr = r["run"].get("selfcal_final_dr")
        out.append(f"| {i} | {r['product']} | {r['date']}, {r['burst_type'] or ''} | "
                   f"{('%.1f' % m['mhz']) if m else '–'}, {win} {('(' + r['tres'] + ' s)') if r.get('tres') else ''} | "
                   f"{r['cal_src'] or ''} {r['cal'] or ''} | {aot} | {('%.0f' % m['snr']) if m else '–'} | "
                   f"{('%.0f' % dr) if dr else '–'} | {('%.0f' % (m['tb'] / 1e6)) if m else '–'} | "
                   f"**{v.get('verdict', '')}** | {v.get('why', '')} | {v.get('redo_watch', '')} |")
    return "\n".join(out)
