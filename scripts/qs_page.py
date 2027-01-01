"""Gallery day page generated from the quiet-Sun controller's products (data/qs/<obsid>).

Used by scripts/quiet_sun_site.py: when data/qs/<obsid>/metrics.json exists the
day page is built here, the same way for every observation, in the 1 December
order:

  heading, facts
  All channels               (the pipeline's standard figure 25_pc_aia24_maps: one AIA 193 Å panel
                              top left, then every channel in the standard colour table; André:
                              one AIA overlay, no AIA under every channel)
  Tests                      (solarburst.qa results per pair, qa/<pair>/qa.json; poor bands and why)
  Calibrator                 (calibrator imaged with its own P-AIRCARS solutions, test C07)
  pointing (added by the caller)
  Steps                      (first the stage graph of the day, qs_stage_graph.py, drawn from the
                              state files qs_pull.py copies; then every step figure, with its lede)

Captions state facts from the metrics only; bands below the recipe's quality
thresholds are labelled with the measured reason. No obsid appears in this code.
"""
from __future__ import annotations

import html
import json
from datetime import datetime
import shutil
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DATA = REPO / "data" / "qs"
GRAPH: dict[str, dict] = {}     # obsid -> stage-graph facts for the caption (filled by copy_media)


def _stage_graph(obsid: str, dest: Path) -> None:
    """Draw the day's stage graph into the media folder, when its state files were pulled."""
    if not (DATA / obsid / "state").is_dir():
        return
    try:
        import qs_stage_graph
        from qs.common import load_catalogue
        if not hasattr(_stage_graph, "cat"):
            _stage_graph.cat = {d.obsid: d for d in load_catalogue()}
        day = _stage_graph.cat.get(obsid)
        info = qs_stage_graph.draw(obsid, day.cal if day else None, dest / "stage_graph.svg",
                                   str(day.date) if day else "")
        info["made"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        info["caption"] = qs_stage_graph.caption(info)
        GRAPH[obsid] = info
    except Exception as e:  # noqa: BLE001  a graph that fails never stops the page
        print(f"stage graph {obsid}: {type(e).__name__}: {e}")


def _e(s) -> str:
    return html.escape(str(s))


def _fmt(v, nd=2):
    return "–" if v is None else f"{v:.{nd}f}"


def available(obsid: str) -> bool:
    return (DATA / obsid / "metrics.json").exists() and (DATA / obsid / "figs" / "index.json").exists()


def copy_media(media_dir: Path, keep=lambda obsid: True) -> dict[str, str]:
    out = {}
    if not DATA.exists():
        return out
    for d in DATA.iterdir():
        if not available(d.name) or not keep(d.name):
            continue
        dest = media_dir / "qs" / d.name
        dest.mkdir(parents=True, exist_ok=True)
        for png in (d / "figs").glob("*.png"):
            if png.name.startswith("26_pc_aia24_overlay"):
                continue    # not shown (André, 23 Dec 2026)
            shutil.copy2(png, dest / png.name)
            svg = png.with_suffix(".svg")
            if svg.exists():      # real text on the page; the PNG stays for thumbnails
                shutil.copy2(svg, dest / svg.name)
                out[f"qs/{d.name}/{png.name}"] = f"media/qs/{d.name}/{svg.name}"
            else:
                out[f"qs/{d.name}/{png.name}"] = f"media/qs/{d.name}/{png.name}"
        gif = d / "figs" / "27_pc_movie.gif"
        if gif.exists():          # the movie of the frames (29 Dec 2026)
            shutil.copy2(gif, dest / gif.name)
            out[f"qs/{d.name}/27_pc_movie.png"] = f"media/qs/{d.name}/{gif.name}"
        _stage_graph(d.name, dest)
        if d.name in GRAPH:
            out[f"qs/{d.name}/stage_graph"] = f"media/qs/{d.name}/stage_graph.svg"
    return out


def _fig(media, key, alt, caption, prefix, made=None):
    """One figure; `made` (YYYY-MM-DD HH:MM) is appended to the caption (André, 28 Dec 2026:
    every image says when it was generated)."""
    src = media.get(key)
    if not src:
        return ""
    if made:
        caption = f'{caption} <span class="made">Made {_e(made)}.</span>'
    return (f'<div class="figure"><img src="{prefix}{src}" alt="{_e(alt)}"></div>\n'
            f'<p class="caption">{caption}</p>\n')


def _made(path: Path, entry: dict | None = None) -> str | None:
    """When a pipeline figure was made: figs/index.json `made` (figs.py since 5a97c95), else
    the file time (kept by the rsync from calculon)."""
    if entry and entry.get("made"):
        return entry["made"]
    if path.exists():
        return datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
    return None


def _pair_mhz(p: str) -> str:
    """'103-104' -> '131.84/133.12', '101' -> '129.28' (coarse channel × 1.28 MHz)."""
    return "/".join(f"{int(c) * 1.28:.2f}" for c in p.split("-"))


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


def _frame_label(obsid: str) -> str:
    """Frame length of a day from its cubes' frame times, e.g. "12.5 s"; "10 s" if unknown."""
    import numpy as np
    for f in sorted((DATA / obsid / "paircars").glob("*_qs.npz")):
        try:
            v = frame_seconds(np.load(f)["times"])
        except Exception:  # noqa: BLE001
            v = None
        if v:
            return f"{v:g} s"
    return "10 s"


def facts_extra(obsid: str) -> list[tuple[str, str]]:
    """Fact rows for a day with pipeline products (replaces the hand-written rows)."""
    base = DATA / obsid
    d = json.loads((base / "derive.json").read_text()) if (base / "derive.json").exists() else {}
    pt = d.get("pointing", {})
    res = (f", data {pt['inttime_s']:g} s / {pt['finechan_khz']:g} kHz"
           if pt.get("inttime_s") and pt.get("finechan_khz") else "")
    m = json.loads((base / "metrics.json").read_text())
    has_cal = bool(m.get("selfcheck"))
    rows = []
    # Interference flagging (29 Dec 2026): which pairs ran with it (pc_run records each run;
    # a pair with maps but no record ran before, without it). A mixed day is said so plainly.
    rec = m.get("interference_flagging") or {}
    ran = sorted(m.get("paircars") or {}, key=lambda x: int(x.split("-")[0]))
    on = [p for p in ran if (rec.get(p) or {}).get("run_with_flagging")]
    off = [p for p in ran if p not in on]
    mhz = lambda ps: ", ".join(_pair_mhz(p) for p in ps)     # the caller escapes fact values
    if on and off:
        rows.append(("Interference flagging", f"Mixed day. With flagging: {mhz(on)} MHz. "
                     f"Without (run before 29 Dec 2026): {mhz(off)} MHz. The two groups were not made "
                     "with the same method; do not compare them as one."))
    elif on:
        rows.append(("Interference flagging", "Narrowband interference flagged before P-AIRCARS (all channels)"))
    # P-AIRCARS's "Quiet sun disk is not detected" (test S05, 30 Dec 2026): its polarisation
    # self-calibration is skipped there.
    nd = [p for p in ran if ((m.get("qa") or {}).get(p) or {}).get("disk_not_detected")]
    if nd:
        rows.append(("Quiet disk", f"Not detected by P-AIRCARS at {mhz(nd)} MHz "
                     f"({len(nd)} of {len(ran)} pairs): no polarisation self-calibration there"))
    # Suspicious leakage tables (test S06, 1 Jan 2027): instrumental, said in one line.
    lk = {c: w for p in ran for c, w in (((m.get("qa") or {}).get(p) or {}).get("leakage_marks") or {}).items()}
    if lk:
        at = lambda what: ", ".join(f"{int(c) * 1.28:.0f}" for c in sorted(lk, key=int) if what in lk[c])
        rows.append(("Instrumental", ". ".join(f"{w[0].upper()}{w[1:]} not reliable at {at(w)} MHz"
                     for w in ("brightness", "circular polarisation") if at(w))
                     + ": the polarisation correction of these channels changed it too much. "
                     "The sources on the Sun are real and stay in the maps"))
    return rows + [("Images", f"P-AIRCARS from the quiet-Sun pipeline, full Stokes, {_frame_label(obsid)} frames{res}, "
                              "AOFlagger off"),
            ("Flux", "From the calibrator (P-AIRCARS with its GGSM sky model)" if has_cal
             else "Self-calibration only, no calibrator")]


def _pairs(m, col):
    return sorted(m.get(col, {}), key=lambda p: int(str(p).split("-")[0]))


QA_CSS = ("<style>table.qa{border-collapse:collapse;font-size:0.85em}table.qa td,table.qa th{border:1px solid #ccc;"
          "padding:2px 6px;text-align:center}table.qa td:first-child{text-align:left}.qa-fail,.qa-error"
          "{background:#f6d5d8}.qa-warn{background:#fbecc8}.qa-pass{background:#dcefdc}</style>")
STATUS_MARK = {"pass": "✓", "warn": "!", "fail": "✗", "error": "✗", "skip": "–", "info": "·"}


def tests_table(base: Path, qa: dict) -> str:
    """One row per test, one column per pair: the worst result of that test in that pair.
    Failed results give their value and limit in the cell's tooltip. Below the table: the
    verdict per pair and the fix-library entries the failed tests point to."""
    rows: dict[str, dict] = {}
    titles: dict[str, str] = {}
    pairs = sorted(qa, key=lambda p: int(str(p).split("-")[0]))
    order = ["error", "fail", "warn", "pass", "info", "skip"]
    for p in pairs:
        f = base / "qa" / p / "qa.json"
        if not f.exists():
            continue
        for r in json.loads(f.read_text())["results"]:
            titles[r["id"]] = r["title"]
            cur = rows.setdefault(r["id"], {}).get(p)
            if cur is None or order.index(r["status"]) < order.index(cur["status"]):
                rows[r["id"]][p] = r
    if not rows:
        return ""
    def _sort_key(tid):   # pipeline order D, C, S, I (as solarburst.qa)
        return ("DCSI".find(tid[0]) % 99, int("".join(c for c in tid[1:] if c.isdigit()) or 0))
    h = [QA_CSS + '<table class="qa"><tr><th>Test</th>' + "".join(f"<th>{_e(p)}</th>" for p in pairs) + "</tr>"]
    for tid in sorted(rows, key=_sort_key):
        cells = []
        for p in pairs:
            r = rows[tid].get(p)
            if r is None:
                cells.append("<td></td>")
                continue
            tip = " ".join(x for x in (r.get("where", ""), str(r["value"]) if r.get("value") is not None else "",
                                       f"limit {r['expected']}" if r.get("expected") else "", r.get("message", ""))
                           if x)
            cells.append(f'<td class="qa-{r["status"]}" title="{_e(tip)}">{STATUS_MARK.get(r["status"], "?")}</td>')
        h.append(f'<tr><td>{_e(tid)} {_e(titles[tid])}</td>' + "".join(cells) + "</tr>")
    h.append("</table>\n")
    cap = ('<p class="caption">✓ pass, ! warning, ✗ fail, · not measurable, – not applicable. Hover a cell for the value and '
           'the limit. The tests are described in docs/qa-tests.md.</p>\n')
    # The per-channel reasons stay in data/qs/<obsid>/qa/*.json, not on the page (André, 29 Dec 2026).
    return "".join(h) + cap


def body(d: dict, head_block: str, media: dict[str, str], pointing_html: str, prefix: str = "../") -> str | None:
    o = d["obsid"]
    if not available(o):
        return None
    base = DATA / o
    m = json.loads((base / "metrics.json").read_text())
    idx = json.loads((base / "figs" / "index.json").read_text())["figures"]
    figs = {e["file"]: e for e in idx if not e.get("error")}

    def made(f):
        return _made(base / "figs" / f, figs.get(f))
    shown_times = [t for t in (made(e["file"]) for e in idx if not e.get("error")) if t]
    out = [head_block]
    newest = max(shown_times + [t for t in [_made(base / "metrics.json")] if t],
                 default=None)
    if newest:
        out.append(f'<p class="note updated">Last updated {_e(newest)} (newest result on this page). '
                   'Every figure gives the time it was made.</p>\n')

    # All channels: the pipeline's standard figure, first in the page
    pc = m.get("paircars", {})
    top = "25_pc_aia24_maps.png"
    if top in figs:
        # No peaks in the caption: the figure prints each channel's peak, and metrics
        # paircars.self.peak_mk is a different number (17 Sep 2014: 8-10x higher above 100 MHz).
        failed = [p for p in _pairs(m, "paircars")
                  if not any(w in pc[p].get("self", {}).get("result", "") for w in ("Successful", "successfully executed"))]
        cap = _e(figs[top]["lede"]) + " Each panel gives its peak brightness temperature."
        if failed:
            cap += f" No map for pairs {', '.join(failed)}."
        out.insert(len(out), '<h2 class="section">P-AIRCARS, all channels</h2>\n')
        out.append(_fig(media, f"qs/{o}/{top}", figs[top]["step"], cap, prefix, made(top)))
    mv = "27_pc_movie.png"
    if mv in figs and not figs[mv].get("error"):
        out.append(f'<h2 class="section">P-AIRCARS, all channels, movie of the {_frame_label(o)} frames</h2>\n')
        out.append(_fig(media, f"qs/{o}/{mv}", figs[mv]["step"], _e(figs[mv]["lede"]), prefix, made(mv)))

    # context: GOES and the MWA dynamic spectrum (pipeline figure 01_goes_dynspec)
    ctx = next((e for e in idx if e["file"].startswith("01_goes_dynspec") and not e.get("error")), None)
    if ctx:
        out.append('<h2 class="section">GOES and the MWA dynamic spectrum</h2>\n')
        out.append(_fig(media, f"qs/{o}/{ctx['file']}", ctx["step"], _e(ctx["lede"]), prefix, made(ctx["file"])))

    # tests
    qa = m.get("qa", {})
    if qa:
        out.append('<h2 class="section">Tests</h2>\n')
        out.append(tests_table(base, qa))
    # calibrator
    sc = m.get("selfcheck", {})
    if sc:
        out.append('<h2 class="section">Calibrator</h2>\n')
        dt = d.get("dt_cal")
        out.append(f'<p class="note">Calibrator {_e(d.get("cal_name") or "")} {_e(d.get("cal_obsid") or "")}'
                   + (f", {abs(float(dt)):.1f} h {'before' if float(dt) < 0 else 'after'} the Sun scan" if dt not in (None, "") else "")
                   + ".</p>\n")
        for f, solver in (("21_pc_selfcheck.png", "paircars"),):
            if f in figs:
                pk = [f"{p}: {sc[p][solver]['peak_over_rms']:.0f}" for p in sorted(sc) if solver in sc[p]
                      and sc[p][solver].get("peak_over_rms")]
                out.append(_fig(media, f"qs/{o}/{f}", figs[f]["step"], figs[f]["lede"]
                                + (" Peak/rms " + ", ".join(pk) + "." if pk else ""), prefix, made(f)))

    out.append(pointing_html)

    # steps
    steps = [e for e in idx if not e.get("error") and not e["file"].startswith(("01_goes_dynspec", top, "27_pc_movie"))]
    g = GRAPH.get(o)
    if steps or g:
        out.append('<h2 class="section">Steps</h2>\n')
    if g:
        out.append('<h3>All stages of the day</h3>\n')
        out.append(_fig(media, f"qs/{o}/stage_graph", "Stage graph", _e(g["caption"]), prefix, g["made"]))
    if steps:
        for e in steps:
            out.append(f'<h3>{_e(e["column"])}: {_e(e["step"])}</h3>\n')
            out.append(_fig(media, f"qs/{o}/{e['file']}", e["step"], _e(e["lede"]), prefix, made(e["file"])))
    prov = json.loads((base / "provenance.json").read_text()) if (base / "provenance.json").exists() else {}
    commits = sorted({v.get("commit") for v in prov.values() if isinstance(v, dict)} - {None})
    out.append(f'<p class="note">Recipe version {m.get("recipe_version")} ({_e(m.get("recipe_hash"))}); '
               f'code {", ".join(commits)}. Runs on calculon under the quiet-Sun controller.</p>\n')
    return "".join(out)
