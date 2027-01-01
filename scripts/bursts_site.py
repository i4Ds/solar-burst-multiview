#!/usr/bin/env python3
"""The bursts gallery (i4Ds/mwa-bursts), built from this repo.

Writes into a checkout of the gallery:

  index.html            the bursts list (configs/active/active_days.csv), one row per observation:
                        time span, native time step, why it is on the list, joint observations
                        (configs/active/active_joint.json, scripts/bursts_joint.py), what is imaged already
  o/<obsid>.html        one page per observation: facts, reasons, joint observations per instrument,
                        what is imaged already, and the bursts pipeline's results once processed
  october.html          the burst work of October 2026 (Perth), shown as it was made
  deepdives.html, dd/   the bursts deep dives (docs/deepdive-bursts-*.md)
  media/                figures

Day data come from data/active/<obsid>/bursts (copied from calculon,
/scratch/andre_csillaghy/active/<obsid>/bursts) and figures/active/<obsid>/.

    python scripts/bursts_site.py ~/Projects/mwa-bursts
"""
from __future__ import annotations

import csv
import datetime as dt
import html
import re
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import deepdive_site as dds  # noqa: E402  (markdown conversion, fonts)

GH = "https://github.com/i4Ds/solar-burst-multiview/blob/main/docs/"
LIST = REPO / "configs" / "active" / "active_days.csv"
DATA = REPO / "data" / "active"
FIGS = REPO / "figures" / "active"

BOARD = Path.home() / "mwa-board"                       # October 2026 board (Perth)
# board products kept off the gallery (the board itself is not changed), with the reason
WITHDRAWN = {"1348547272_ch116_s2burst": "its calibrator 1348574416 was converted with AOFlagger on "
             "(ASVO job 929914); taken off on 1 Jan 2027 (André), see the October 2026 deep dive"}


def board_products() -> list[dict]:
    """The October board products shown on the gallery: board.json without WITHDRAWN."""
    import json
    if not (BOARD / "board.json").exists():
        return []
    return [p for p in json.load(open(BOARD / "board.json"))["products"] if p["product"] not in WITHDRAWN]
FLARES = Path.home() / "Projects" / "mwa-flares"         # 30 Sep 2022 flare gallery
STIXMWA = Path.home() / "Projects" / "STIX-MWA" / "_results"   # STIX-MWA results (code stays there)
JOINT = REPO / "configs" / "active" / "active_joint.json"    # scripts/bursts_joint.py
QS_GALLERY = Path.home() / "Projects" / "mwa-quiet-sun"     # quiet-Sun gallery checkout
QS_URL = "https://jubilant-dollop-5y88y7y.pages.github.io/"

GROUPS = {"storm_imaged": "noise storm in quiet maps", "storm_partial": "noise storm, partly imaged",
          "frames_bright": "bright single frames", "quiet_handoff": "handed over by the quiet pipeline",
          "radio_burst": "radio burst (catalogue)", "burst_event": "burst event (October 2026 work)",
          "stix_flare": "STIX flare", "goes_active": "GOES active", "ecallisto_burst": "e-Callisto burst"}

# slug, doc, title, observation pages, one-line finding
DIVES = [
    ("first-frame-20241126", "deepdive-bursts-first-frame-20241126.md",
     "26 November 2024: the first frame, and which bursts are real", ["1416628816"],
     "In frame 1 every channel is 2x brighter, and V/I collapses or the noise is 3x higher: 13 of 14 "
     "first-frame bursts are instrumental (cause not confirmed). On the quiet run's 12.8 s maps, 74 s is no "
     "burst; at 150 s the storm source's flux doubles while the rest of the Sun stays: likely solar. The "
     "burst step now leaves burst frames out of its background and also uses the source's total flux."),
    ("october2026", "deepdive-bursts-october2026.md",
     "The 36 bursts imaged in October 2026: what to keep, what to redo",
     ["1339475176", "1347335176", "1347594008", "1348547272", "1387165944", "1406167216", "1407292216",
      "1416884416", "1419137056", "1419137296", "1419477136", "1446861616", "1446865216", "1446870616",
      "1449551392", "1450835520", "1451778960", "1451779192", "1451801392", "1458877312", "1469325616",
      "1475301616"],
     "17 keep, 15 caveat, 4 redo (instrumental): 30 Sep 2022 ch 116 used an AOFlagger-on calibrator; 21 Dec 2023 "
     "has a broken calibrator bandpass (stripes); 29 Dec 2024 stopped in the uv-taper step; 12 Dec 2025 ch 138 puts "
     "the source at disk centre while its neighbours put it at the limb. The October P-AIRCARS removed calibrator "
     "flags after the first bandpass round in 27 of 34 runs, so the brightness scale is uncertain."),
]


def page(title: str, body: str, root: str, current: str = "", wide: bool = True) -> str:
    src = (REPO / "scripts" / "quiet_sun_site.py").read_text()
    font = "".join(re.findall(r'"([^"]*)"', re.search(r'FONT = \((.*?)\)\n', src, re.S).group(1)))

    def nav(href, name):
        return f"<strong>{name}</strong>" if current == href else f'<a href="{root}/{href}">{name}</a>'
    made = dt.date.today().strftime("%-d %b %Y")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="{font}" rel="stylesheet">
<link rel="stylesheet" href="{root}/css/site.css">
<style>main table:not(.days){{border-collapse:collapse;font-size:0.88em;margin:0.8em 0}}main table:not(.days) td,main table:not(.days) th{{border:1px solid #ccc;padding:3px 7px;vertical-align:top}}table.days td{{font-size:0.86rem}}main img{{max-width:100%}}main code{{font-size:0.9em}}tr.done td{{background:#eef6ee}}.toolbar select{{font:inherit}}</style>
</head>
<body>
<nav class="top wrap-wide">
  <div><a href="{root}/index.html">Solar radio bursts</a> · MWA 2014–2026</div>
  <div>
    {nav("index.html", "List")}
    &ensp;{nav("october.html", "October 2026 work")}
    &ensp;{nav("board/index.html", "Image board")}
    &ensp;{nav("flares/index.html", "30 Sep 2022 flare")}
    &ensp;{nav("stix.html", "STIX and e-Callisto")}
    &ensp;{nav("deepdives.html", "Deep dives")}
    &ensp;{nav("data.html", "Data")}
  </div>
</nav>
<main class="{"wrap-wide" if wide else "wrap"}">
{body}
</main>
<footer class="wrap-wide">
  Page updated {made}. Bursts pipeline (P-AIRCARS, native time step, Stokes IQUV).
  <a href="https://github.com/i4Ds/mwa-quiet-sun">Quiet Sun</a> ·
  <a href="https://github.com/i4Ds/mwa-bursts">Bursts</a>
</footer>
</body>
</html>
"""


def bursts_of(obsid: str) -> list[dict]:
    f = DATA / obsid / "bursts" / "bursts.csv"
    return [r for r in csv.DictReader(open(f)) if r.get("status") == "ok"] if f.exists() else []


# ---------------------------------------------------------------- list facts

def _t(s: str) -> str:
    """'2024-11-26T03:59:58.000Z' or '2024-11-26 03:59:58' -> '03:59:58'."""
    return (s or "").replace("T", " ")[11:19]


def _date(s: str) -> str:
    return dt.datetime.fromisoformat(s[:10]).strftime("%-d %b %Y")


def _date_long(s: str) -> str:
    return dt.datetime.fromisoformat(s[:10]).strftime("%-d %B %Y")


def _mhz(m: dict) -> list[float]:
    return [float(x) for x in str(m.get("channel_center_frequencies_mhz_csv") or "").split(",") if x.strip()]


def _step(m: dict) -> str:
    it, fr = m.get("int_time"), m.get("freq_res")
    if it in (None, ""):
        return "—"
    s = f"{float(it):g} s"
    return s + (f" · {float(fr):g} kHz" if fr not in (None, "") else "")


def _chans(m: dict) -> str:
    f = _mhz(m)
    return f"{len(f)} · {min(f):.0f}–{max(f):.0f} MHz" if f else "—"


def _flare_runs() -> list[list[str]]:
    """Rows of the 30 Sep 2022 flare runs table (time, observation, what, result)."""
    f = FLARES / "runs.html"
    if not f.exists():
        return []
    t = f.read_text()
    out = []
    for tr in re.findall(r"<tr.*?</tr>", t, re.S):
        c = [html.unescape(re.sub(r"<[^>]+>|\s+", " ", x)).strip() for x in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]
        if len(c) >= 4 and c[1].isdigit():
            out.append(c)
    return out



def _flare_captions() -> dict[str, str]:
    """media file -> caption, from the 30 Sep 2022 flare pages."""
    out = {}
    for f in FLARES.glob("*.html"):
        t = f.read_text()
        for m in re.finditer(r'<img src="media/([^"]+)" alt="([^"]*)"[^>]*>(?:</div>\s*<p class="caption">(.*?)</p>)?', t, re.S):
            cap = html.unescape(re.sub(r"<[^>]+>", "", m.group(3) or "")).strip()
            out.setdefault(m.group(1), cap or html.unescape(m.group(2)))
    return out


FLARE_OBS = {"1348545200": ("1348545200_",), "1348543720": ("quiet_sun_ch107",),
             "1348547272": ("burst", "paircars_", "pfss_", "quiet_sun_ch107", "quiet_sun_ch116")}
BOARD_SUFFIX = {"_euv": "map on AIA 193 Å", "_full": "map", "_spectrum": "dynamic spectrum during the observation",
                "_combined": "map, AIA and spectrum", "_peak": "peak frame"}


def media_of(o: str, j: dict, fcap: dict[str, str]) -> list[dict]:
    """Every image, movie and data file made earlier for this observation, as paths inside the
    gallery (board/, flares/, media/stix/, media/qs/): nothing is copied twice."""
    out = []

    def cap_board(stem: str) -> str:
        rest = stem[len(o) + 1:]
        kind = next((v for k, v in BOARD_SUFFIX.items() if rest.endswith(k)), "")
        prod = rest
        for k in BOARD_SUFFIX:
            if prod.endswith(k):
                prod = prod[: -len(k)]
        return f"October 2026 board: {prod.replace('_', ' ')}" + (f", {kind}" if kind else "")
    def shown(f: Path) -> bool:
        return not any(f.name.startswith(n) for n in WITHDRAWN)
    for f in filter(shown, sorted((BOARD / "img").glob(f"{o}_*.png"))):
        out.append({"kind": "img", "src": f"board/img/{f.name}", "cap": cap_board(f.stem), "from": "board"})
    for f in filter(shown, sorted((BOARD / "movies").glob(f"{o}_*.mp4"))):
        out.append({"kind": "video", "src": f"board/movies/{f.name}", "cap": cap_board(f.stem) + ", movie",
                    "from": "board"})
    for f in sorted((BOARD / "data").glob(f"{o}_*")):
        out.append({"kind": "data", "src": f"board/data/{f.name}", "cap": f"Map values ({f.name})", "from": "board"})
    for f in sorted((FLARES / "media").glob("*.png")):
        if any(f.name.startswith(p) for p in FLARE_OBS.get(o, ())):
            out.append({"kind": "img", "src": f"flares/media/{f.name}",
                        "cap": "30 Sep 2022 flare work: " + fcap.get(f.name, f.stem), "from": "flares"})
    ids = [x["flare_id"] for x in j.get("stix", [])]
    for i in ids:
        for f in sorted((STIXMWA / "plots").rglob(f"*{i}*.png")):
            rel = f.relative_to(STIXMWA).as_posix()
            out.append({"kind": "img", "src": f"media/stix/{rel}",
                        "cap": f"STIX-MWA: STIX flare {i}, e-Callisto spectrogram and STIX light curves "
                               f"({f.parent.name.replace('_', ' ')})", "from": "stix"})
    if o == "1348547272":
        for n in ("flare_20220930_spectrogram_mwa.png", "flare_20220930_spectrogram.png"):
            if (STIXMWA / "plots" / n).exists():
                out.append({"kind": "img", "src": f"media/stix/plots/{n}",
                            "cap": "STIX-MWA: 30 Sep 2022, e-Callisto spectrogram" + (" with the MWA channels" if "mwa" in n else ""),
                            "from": "stix"})
    for v in sorted((STIXMWA / "mwa_vids").rglob("*.mp4")) if (STIXMWA / "mwa_vids").exists() else []:
        if o in v.name or any(i in v.name for i in ids):
            out.append({"kind": "video", "src": f"media/stix/{v.relative_to(STIXMWA).as_posix()}",
                        "cap": f"STIX-MWA movie: {v.stem.replace('_', ' ')}", "from": "stix"})
    q = QS_GALLERY / "media" / "qs" / o / "25_pc_aia24_maps.png"
    if q.exists() and (QS_GALLERY / "o" / f"{o}.html").exists() and "25_pc_aia24_maps" in (QS_GALLERY / "o" / f"{o}.html").read_text():
        out.append({"kind": "img", "src": f"media/qs/{o}.png",
                    "cap": "Quiet-Sun pipeline: all channels with AIA 193 Å (scan mean, Stokes I). "
                           f'More on the <a href="{QS_URL}o/{o}.html">quiet-Sun page</a>.', "html": True, "from": "qs"})
    return out


def media_html(items: list[dict], root: str) -> str:
    out = []
    data = [x for x in items if x["kind"] == "data"]
    for x in items:
        cap = x["cap"] if x.get("html") else html.escape(x["cap"])
        if x["kind"] == "img":
            out.append(f'<div class="figure"><a href="{root}{x["src"]}"><img loading="lazy" src="{root}{x["src"]}" '
                       f'alt=""></a></div><p class="caption">{cap}</p>')
        elif x["kind"] == "video":
            out.append(f'<div class="figure"><video controls preload="metadata" style="width:100%" '
                       f'src="{root}{x["src"]}"></video></div><p class="caption">{cap}</p>')
    if data:
        out.append('<p class="note">Data: ' + " · ".join(f'<a href="{root}{x["src"]}">{html.escape(x["cap"])}</a>'
                                                        for x in data) + "</p>")
    return "\n".join(out)


def imaged(o: str, row: dict, j: dict, board: list[dict], runs: list[list[str]], gallery: Path) -> list[dict]:
    """What of this observation has been imaged already, anywhere: the October 2026 board,
    the 30 Sep 2022 flare work, the STIX-MWA movies, the quiet-Sun pipeline and this pipeline."""
    out = []
    for pr in board:
        if pr["sun"] != o:
            continue
        ch = int(pr["ch"]) if str(pr.get("ch", "")).isdigit() else None
        thumb = ""
        f = BOARD / "img" / f"{pr['product']}_euv.png"
        if f.exists():
            thumb = f"media/october/{f.name}"
        tr = pr.get("trange", "")
        span = " – ".join(x.split("/")[-1] for x in tr.split("~")) if tr else ""
        out.append({"what": "October 2026 board (Perth), P-AIRCARS, Stokes I", "span": span,
                    "step": f'{pr.get("tres", "")} s', "chans": f"ch {ch} ({ch * 1.28:.1f} MHz)" if ch else "",
                    "n": pr.get("n_images", ""), "href": f"october.html#{pr['product']}", "thumb": thumb,
                    "result": pr.get("state", "")})
    for c in runs:
        if c[1] == o:
            out.append({"what": "30 Sep 2022 flare work: " + c[2], "span": c[0], "step": "", "chans": "",
                        "n": "", "href": "flares/runs.html", "thumb": "", "result": c[3]})
    stix_ids = {s["flare_id"] for s in j.get("stix", [])}
    vids = sorted((STIXMWA / "mwa_vids").rglob("*.mp4")) if (STIXMWA / "mwa_vids").exists() else []
    mine = [v for v in vids if o in v.name or any(i in v.name for i in stix_ids)]
    if mine:
        out.append({"what": f"STIX-MWA movies ({len(mine)}): " + ", ".join(v.stem for v in mine[:4])
                    + (" …" if len(mine) > 4 else ""), "span": "", "step": "", "chans": "", "n": str(len(mine)),
                    "href": "stix.html#movies", "thumb": "", "result": ""})
    q = QS_GALLERY / "o" / f"{o}.html"
    if q.exists() and "25_pc_aia24_maps" in q.read_text():
        t = re.sub(r"<[^>]+>", " ", q.read_text())
        m = re.search(r"(\d+(?:\.\d+)?) s frames", t)
        png = QS_GALLERY / "media" / "qs" / o / "25_pc_aia24_maps.png"
        thumb = ""
        if png.exists():
            (gallery / "media" / "qs").mkdir(parents=True, exist_ok=True)
            shutil.copy2(png, gallery / "media" / "qs" / f"{o}.png")
            thumb = f"media/qs/{o}.png"
        out.append({"what": "Quiet-Sun pipeline, P-AIRCARS, all channels, Stokes I", "span": "whole scan",
                    "step": f"{m.group(1)} s" if m else "", "chans": f"{len(_mhz(j.get('mwa', {})))} channels",
                    "n": "", "href": f"{QS_URL}o/{o}.html", "thumb": thumb, "result": ""})
    rows = bursts_of(o)
    if rows:
        out.append({"what": "Bursts pipeline, P-AIRCARS, Stokes I, Q, U, V", "span": "whole scan",
                    "step": "", "chans": "", "n": "", "href": f"o/{o}.html", "thumb": "",
                    "result": f'{sum(r["origin"] == "solar" for r in rows)} solar of {len(rows)} bursts'})
    return out


def joint_short(j: dict) -> list[str]:
    """One short item per instrument with an event during (or near) the observation."""
    out = []
    g = [x for x in j.get("goes", []) if x["class"]]
    if g:
        during = [x for x in g if x.get("during")]
        best = max(during or g, key=lambda x: (x["class"][:1] in "BCMX" and "ABCMX".index(x["class"][0]),
                                                float(x["class"][1:] or 0)))
        out.append(f'GOES {best["class"]}' + ("" if during else " (±1 h)"))
    if j.get("stix"):
        best = max(j["stix"], key=lambda x: x["cts_25_50keV"] and float(x["cts_25_50keV"]) or 0)
        out.append(f'STIX {best["est_class"] or ""}'.strip() + (f' ×{len(j["stix"])}' if len(j["stix"]) > 1 else ""))
    if j.get("ecal"):
        n = max(int(x["n_stations"] or 0) for x in j["ecal"])
        types = sorted({x["type"] for x in j["ecal"] if x["type"]})
        out.append(f'e-Callisto {"/".join(types)} ({n} st.)')
    r = j.get("radio")
    if r:
        lm = r.get("lm_bursts_scan")
        if r.get("lm_have") == "True" and lm not in ("", None) and float(lm) > 0:
            out.append(f"Learmonth {float(lm):g}")
        aa = r.get("assa_bursts_scan")
        if r.get("assa_have") == "True" and aa not in ("", None) and float(aa) > 0:
            out.append(f"ASSA {float(aa):g}")
    return out


def why(row: dict) -> str:
    """Why the observation is on the list: the measured numbers, not just the group."""
    g = GROUPS.get(row["group"], row["group"])
    ev = re.sub(r"\b1 stations\b", "1 station", (row.get("evidence") or "").strip())
    if not ev:
        return g[:1].upper() + g[1:]
    if row["group"] in ("ecallisto_burst", "stix_flare"):       # the evidence already names it
        return ev
    return f"{g[:1].upper() + g[1:]}: {ev}"


def facts_html(items: list[tuple[str, str]]) -> str:
    return '<dl class="facts">' + "".join(f"<div><dt>{html.escape(k)}</dt><dd>{v}</dd></div>" for k, v in items) + "</dl>\n"


def _tbl(head: list[str], rows: list[list[str]]) -> str:
    th = "".join(f"<th>{html.escape(h)}</th>" for h in head)
    tr = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div style="overflow-x:auto"><table class="plain"><tr>{th}</tr>{tr}</table></div>'


def day_page(gallery: Path, o: str, row: dict, j: dict, im: list[dict], prev: dict | None, nxt: dict | None,
             med: list[dict] | None = None) -> None:
    m = j.get("mwa") or {}
    start = m.get("starttime_utc") or row["starttime_utc"]
    stop = m.get("stoptime_utc") or ""
    e = html.escape
    f = _mhz(m)
    data = {"qs": "on calculon (tar the quiet run used)", "nas": "on the NAS (tar)", "asvo": "ASVO request needed",
            "embargoed": "embargoed in the archive", "submitted": "ASVO job submitted"}.get(row["data"], row["data"])
    items = [("Start", f"{_t(start)} UT"), ("End", f"{_t(stop)} UT" if stop else "—"),
             ("Duration", f'{m.get("duration") or row["duration"] or "—"} s'),
             ("Time step", f'{float(m["int_time"]):g} s' if m.get("int_time") not in (None, "") else "—"),
             ("Frequency step", f'{float(m["freq_res"]):g} kHz' if m.get("freq_res") not in (None, "") else "—"),
             ("Channels", e(_chans(m))), ("Observation", o),
             ("Array", e(str(m.get("mwa_array_configuration") or "—"))),
             ("Project", e(f'{m.get("projectid", "")} {m.get("obsname", "")}'.strip() or "—")),
             ("Tiles", f'{m.get("good_tiles", "—")} good of {m.get("total_tiles", "—")}'),
             ("Data quality", e(str(m.get("dataqualityname") or "—"))),
             ("Sun elevation", f'{float(m["sun_elevation"]):.1f}°' if m.get("sun_elevation") not in (None, "") else "—"),
             ("Calibrator", e(f'{row["cal_name"]} {row["cal_obs_id"]} ({float(row["cal_dt_h"]):+.1f} h)')
              if row.get("cal_obs_id") else "none listed"),
             ("Visibilities", e(data))]
    parts = [f'<p class="kicker">Solar radio bursts · MWA</p>\n<h1>{_date_long(start)}, {_t(start)[:5]}–{_t(stop)[:5]} UT</h1>\n',
             facts_html(items)]
    parts.append('<h2 class="section">Why it is on the list</h2>\n<ul>'
                 f'<li>{e(why(row))}</li>'
                 + (f'<li>Quiet-Sun pipeline activity step: {e(row["quiet_handoff"])}</li>' if row.get("quiet_handoff") else "")
                 + "".join(f"<li>{e(x)}</li>" for x in joint_short(j)) + "</ul>")
    # imaged already
    if im or med:
        ims = ['<h2 class="section" id="imaged">Earlier results</h2>',
               '<p class="note">Everything made for this observation before the bursts pipeline: what was imaged, '
               'then every image, movie and data file.</p>']
        for x in im:
            href = x["href"] if x["href"].startswith("http") else "../" + x["href"]
            if x["href"] == f"o/{o}.html":
                continue
            line = " · ".join(v for v in (x["span"], x["step"], x["chans"],
                                          (f'{x["n"]} image' + ('' if str(x['n']) == '1' else 's')) if str(x["n"]).isdigit() and "movies" not in x["what"] else "",
                                          x["result"]) if v)
            ims.append(f'<p class="caption"><a href="{href}">{e(x["what"])}</a>{(". " + e(line.rstrip("."))) if line else ""}.</p>')
        if med:
            ims.append(media_html(med, "../"))
        parts.append("\n".join(ims))
    # joint observations, one table per instrument
    js = ['<h2 class="section">Joint observations</h2>']
    g = j.get("goes", [])
    js.append("<h3>GOES X-ray flares (NOAA SWPC), during or within 1 h</h3>" + (_tbl(
        ["Class", "Start", "Peak", "End", "NOAA AR", "During the observation"],
        [[e(x["class"]), _t(x["start"]), _t(x["peak"]), _t(x["end"]), e(x["ar"]), "yes" if x.get("during") else "no"]
         for x in g]) if g else '<p class="note">None.</p>'))
    s = j.get("stix", [])
    js.append("<h3>STIX flares (Solar Orbiter), times at Earth</h3>" + (_tbl(
        ["Flare", "Start", "Peak", "End", "Est. GOES class", "GOES at flare", "Seen from Earth", "25–50 keV counts",
         "Position (arcsec)"],
        [[e(x["flare_id"]), _t(x["start"]), _t(x["peak"]), _t(x["end"]), e(x["est_class"]), e(x["goes_class"]),
          e(x["visible_from_earth"] or "—"), e(x["cts_25_50keV"]),
          (f'({float(x["hpc_x"]):.0f}, {float(x["hpc_y"]):.0f})' if x["hpc_x"] else "—")] for x in s])
        if s else ('<p class="note">None.</p>' if start[:4] >= "2021" else
                   '<p class="note">No STIX data (Solar Orbiter science from 2021).</p>')))
    c = j.get("ecal", [])
    js.append("<h3>e-Callisto radio bursts</h3>" + (_tbl(
        ["Type", "Start", "End", "Overlap (s)", "Stations"],
        [[e(x["type"]), _t(x["start"]), _t(x["end"]), e(x["overlap_s"]), f'{e(x["n_stations"])}: {e(x["stations"])}']
         for x in c]) if c else '<p class="note">None in the e-Callisto burst list.</p>'))
    r = j.get("radio")
    if r:
        js.append("<h3>Learmonth and ASSA spectrographs, bursts in the scan</h3>" + _tbl(
            ["Learmonth", "ASSA"],
            [[(f'{float(r["lm_bursts_scan"] or 0):g}' if r["lm_have"] == "True" else "no data"),
              (f'{float(r["assa_bursts_scan"] or 0):g}' if r["assa_have"] == "True" else "no data")]]))
    parts.append("\n".join(js))
    # results of this pipeline
    rows = bursts_of(o)
    figs = sorted((FIGS / o).glob("*.png")) if (FIGS / o).exists() else []
    if rows or figs:
        med = gallery / "media" / o
        med.mkdir(parents=True, exist_ok=True)
        blocks = ['<h2 class="section">Bursts pipeline</h2>']
        for fg in figs:
            shutil.copy2(fg, med / fg.name)
            cap = FIGS / o / (fg.stem + ".txt")
            cap = cap.read_text().strip() if cap.exists() else ""
            blocks.append(f'<div class="figure"><img src="../media/{o}/{fg.name}" alt="{e(fg.stem)}"></div>'
                          f'<p class="caption">{e(cap)}</p>')
        if rows:
            n = {k: sum(r["origin"] == k for r in rows) for k in ("solar", "instrumental", "unclassified")}
            ev = len({r["event_id"] for r in rows if r["origin"] == "solar"})
            blocks.append(f'<p>{n["solar"]} solar bursts in {ev} events, {n["unclassified"]} unclassified, '
                          f'{n["instrumental"]} instrumental.</p>')
            hd = ["burst_id", "t_peak", "duration_s", "freq_mhz", "tb_peak_mk", "flux_sfu", "vi", "origin", "note"]
            nm = ["Burst", "Peak (UT)", "Duration (s)", "MHz", "T_B (MK)", "Flux (SFU)", "V/I", "Origin", "Note"]
            blocks.append(_tbl(nm, [[e(str(r.get(h, ""))) for h in hd]
                                    for r in sorted(rows, key=lambda r: (r["t_peak"], float(r["freq_mhz"])))]))
        parts.append("\n".join(blocks))
    dives = [f'<a href="../dd/{sl}.html">{e(t)}</a>' for sl, _, t, obs, _ in DIVES if o in obs]
    if dives:
        parts.append(f'<p class="note">Deep dive: {" · ".join(dives)}.</p>')

    def lab(d):
        return f'{_date_long(d["starttime_utc"])}, {_t(d["starttime_utc"])[:5]} UT'
    parts.append('<div class="pager">'
                 + (f'<a href="{prev["obs_id"]}.html">← {lab(prev)}</a>' if prev else "<span></span>")
                 + (f'<a href="{nxt["obs_id"]}.html">{lab(nxt)} →</a>' if nxt else "<span></span>") + "</div>")
    (gallery / "o").mkdir(exist_ok=True)
    (gallery / "o" / f"{o}.html").write_text(page(f"{_date_long(start)} · Solar radio bursts", "\n".join(parts), "..",
                                                  wide=False))


LIST_JS = """(function () {
  const q = document.getElementById("q");
  const chips = [...document.querySelectorAll(".chip")];
  let year = "all";
  const on = new Set();
  function apply() {
    const needle = (q.value || "").trim().toLowerCase();
    document.querySelectorAll("table.days tbody tr").forEach((tr) => {
      let ok = year === "all" || tr.dataset.year === year;
      on.forEach((f) => { if (tr.dataset[f] !== "1") ok = false; });
      if (needle && !(tr.dataset.text || "").includes(needle)) ok = false;
      tr.classList.toggle("hidden", !ok);
    });
    document.querySelectorAll(".year-head").forEach((h) => {
      const t = document.querySelector("table.days[data-year='" + h.dataset.year + "']");
      const any = [...t.querySelectorAll("tbody tr")].some((tr) => !tr.classList.contains("hidden"));
      h.classList.toggle("hidden", !any); t.classList.toggle("hidden", !any);
    });
  }
  chips.forEach((b) => b.addEventListener("click", () => {
    if (b.dataset.year) {
      year = b.dataset.year;
      chips.filter((c) => c.dataset.year).forEach((c) => c.setAttribute("aria-pressed", c === b ? "true" : "false"));
    } else {
      const f = b.dataset.filter;
      on.has(f) ? on.delete(f) : on.add(f);
      b.setAttribute("aria-pressed", on.has(f) ? "true" : "false");
    }
    apply();
  }));
  q.addEventListener("input", apply);
})();
"""


def done_grid(days: list[dict], IM: dict, MED: dict) -> str:
    """Front page: one card per observation with earlier results, newest first, linking to its page."""
    cards = []
    for d in sorted(days, key=lambda d: d["starttime_utc"], reverse=True):
        o, med = d["obs_id"], [x for x in MED[d["obs_id"]] if x["kind"] == "img"]
        if not med and not IM[o]:
            continue
        pick = next((x for x in med if x["src"].endswith("_euv.png")), None) or \
            next((x for x in med if x["from"] in ("qs", "flares")), None) or (med[0] if med else None)
        what = sorted({x["what"].split(",")[0].split(":")[0].split("(")[0].strip() for x in IM[o]}
                      | {{"board": "October 2026 board", "flares": "30 Sep 2022 flare work", "stix": "STIX-MWA",
                          "qs": "Quiet-Sun pipeline"}[x["from"]] for x in MED[o]})
        nimg = sum(x["kind"] == "img" for x in MED[o])
        nvid = sum(x["kind"] == "video" for x in MED[o])
        img = f'<img loading="lazy" src="{pick["src"]}" alt="">' if pick else ""
        cards.append(f'<a class="card" href="o/{o}.html#imaged">{img}<b>{_date(d["starttime_utc"])}, '
                     f'{_t(d["starttime_utc"])[:5]} UT</b><span>{html.escape(" · ".join(what))}</span>'
                     f'<span>{nimg} images{f", {nvid} movies" if nvid else ""}</span></a>')
    return (f'<h2 class="section">Done so far ({len(cards)} observations)</h2>\n'
            '<p class="note">Everything imaged or plotted before the bursts pipeline, gathered per observation: the '
            'October 2026 board, the 30 Sep 2022 flare, the STIX-MWA spectrograms and movies, the storm days of the '
            'quiet-Sun pipeline. Click a card for all images, movies and data of that observation. The collections '
            'as they were made: <a href="october.html">October 2026 work</a> · <a href="board/index.html">image '
            'board</a> · <a href="flares/index.html">30 Sep 2022 flare</a> · <a href="stix.html">STIX and '
            'e-Callisto</a>.</p>\n'
            '<style>.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(13rem,1fr));gap:0.9rem;'
            'margin:0 0 2rem}.card{display:flex;flex-direction:column;gap:0.2rem;color:var(--ink);text-decoration:none;'
            'border:1px solid var(--rule);padding:0.5rem;background:#fbf8f2}.card img{width:100%;aspect-ratio:1;'
            'object-fit:cover;background:#fff}.card span{color:var(--mute);font-size:0.8rem}.card:hover{border-color:'
            'var(--sienna)}</style>\n<div class="cards">' + "".join(cards) + "</div>\n")


def data_page(gallery: Path, days: list[dict]) -> None:
    """Data: the tables behind the gallery, downloadable."""
    import json
    out = gallery / "data"
    out.mkdir(exist_ok=True)
    shutil.copy2(LIST, out / "active_days.csv")
    shutil.copy2(JOINT, out / "active_joint.json")
    goes = []
    for f in sorted((REPO / "configs" / "active" / "goes_flares").glob("*.csv")):
        goes += list(csv.DictReader(open(f)))
    with open(out / "goes_flares.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, ["start", "peak", "end", "class", "ar"])
        w.writeheader()
        w.writerows(goes)
    cats = []
    for d in days:
        f = DATA / d["obs_id"] / "bursts" / "bursts.csv"
        if f.exists():
            shutil.copy2(f, out / f'bursts_{d["obs_id"]}.csv')
            cats.append(d["obs_id"])
    rows = [("active_days.csv", "The list: one row per observation, why it is on it, where the visibilities are."),
            ("active_joint.json", "Per observation: MWA archive metadata, GOES flares, STIX flares, e-Callisto bursts, "
                                  "Learmonth/ASSA counts."),
            ("goes_flares.csv", f"GOES X-ray flares (NOAA SWPC via HEK) for the months of the list, {len(goes)} flares.")]
    rows += [(f"bursts_{o}.csv", f"Burst catalogue of {o} (bursts pipeline).") for o in cats]
    ext = [("../board/board.json", "October 2026 board: products, frames, light curves, calibration."),
           ("../board/data/", "October 2026 board: map values per product (text)."),
           ("../media/stix/mwa_stix_overlap/stix_flares_with_mwa.csv", "STIX flares during MWA observations (STIX-MWA)."),
           ("../media/stix/mwa_stix_overlap/best_candidates_M_X_earth_archived.csv", "STIX M/X flares seen from Earth with archived MWA data."),
           ("../media/stix/ecallisto_mwa_bursts/burst_mwa_pairs.csv", "e-Callisto bursts during MWA observations, with stations."),
           ("../media/stix/ecallisto_mwa_bursts/burst_ranking.csv", "e-Callisto bursts ranked by strength."),
           ("../media/stix/my_mwa_obs/mwa_obs_inventory.csv", "MWA Sun observation inventory (STIX-MWA).")]
    trs = "".join(f'<tr><td><a href="data/{f}">{f}</a></td><td>{html.escape(t)}</td></tr>' for f, t in rows)
    trs += "".join(f'<tr><td><a href="{f[3:]}">{f[3:]}</a></td><td>{html.escape(t)}</td></tr>' for f, t in ext)
    body = ('<h1>Data</h1>\n<p class="lede">The tables behind the gallery. Visibilities and full image cubes stay '
            'on calculon (/scratch/andre_csillaghy/active) and the NAS.</p>\n'
            f'<table class="plain"><tr><th>File</th><th>What</th></tr>{trs}</table>')
    (gallery / "data.html").write_text(page("Data · Solar radio bursts", body, ".", "data.html"))


def list_page(gallery: Path, days: list[dict], J: dict, IM: dict, MED: dict) -> None:
    e = html.escape
    days = sorted(days, key=lambda d: d["starttime_utc"])
    srt_days = days
    flags = {}
    for d in days:
        o, j = d["obs_id"], J.get(d["obs_id"], {})
        flags[o] = {"goes": any(x.get("during") and x["class"][:1] in "CMX" for x in j.get("goes", [])),
                    "stix": bool(j.get("stix")), "ecal": bool(j.get("ecal")),
                    "storm": d["group"] in ("storm_imaged", "storm_partial", "frames_bright", "quiet_handoff")
                    or bool(d.get("quiet_handoff")),
                    "october": d["group"] == "burst_event", "imaged": bool(IM[o] or MED[o]), "done": bool(bursts_of(o))}
    n = len(days)
    cnt = {k: sum(f[k] for f in flags.values()) for k in ("goes", "stix", "ecal", "imaged", "done")}
    years = sorted({d["starttime_utc"][:4] for d in days})
    chips = ['<button type="button" class="chip" data-year="all" aria-pressed="true">All years</button>']
    chips += [f'<button type="button" class="chip" data-year="{y}" aria-pressed="false">{y}</button>' for y in years]
    for k, lab in (("goes", "GOES C or above during"), ("stix", "STIX flare"), ("ecal", "e-Callisto burst"),
                   ("storm", "Noise storm in quiet maps"), ("october", "October 2026 candidate"),
                   ("imaged", "Imaged already"), ("done", "Bursts pipeline done")):
        chips.append(f'<button type="button" class="chip" data-filter="{k}" aria-pressed="false">{lab}</button>')
    blocks = []
    for y in years:
        yd = [d for d in days if d["starttime_utc"][:4] == y]
        trs = []
        for d in yd:
            o, j = d["obs_id"], J.get(d["obs_id"], {})
            m = j.get("mwa") or {}
            start, stop = m.get("starttime_utc") or d["starttime_utc"], m.get("stoptime_utc") or ""
            jt = joint_short(j)
            im = IM[o]
            if flags[o]["done"]:
                rows = bursts_of(o)
                st = f'<a class="status mapped" href="o/{o}.html">{sum(r["origin"] == "solar" for r in rows)} solar / {len(rows)}</a>'
            elif im or MED[o]:
                lines = [e(x["what"].split(",")[0].split(":")[0]) + (f' · {e(x["step"])}' if x["step"] else "")
                         for x in im] or [f'{sum(x["kind"] != "data" for x in MED[o])} plots (STIX-MWA)']
                st = f'<a class="status waiting" href="o/{o}.html#imaged">' + "<br>".join(lines) + "</a>"
            else:
                st = '<span class="status none">Not yet</span>'
            text = " ".join([d["starttime_utc"][:10], _date_long(start), o, why(d), " ".join(jt)]).lower()
            trs.append(
                f'<tr data-year="{y}" ' + " ".join(f'data-{k}="{int(v)}"' for k, v in flags[o].items())
                + f' data-text="{e(text)}">'
                f'<td><a class="date" href="o/{o}.html">{_date(start)}</a></td>'
                f'<td class="mono">{_t(start)[:8]}–{_t(stop)[:8]}</td>'
                f'<td class="hide-sm mono">{o}</td>'
                f'<td class="mono">{e(_step(m))}</td>'
                f'<td class="hide-sm">{e(_chans(m))}</td>'
                f'<td>{e(why(d))}</td>'
                f'<td>{"<br>".join(e(x) for x in jt) or "—"}</td>'
                f"<td>{st}</td></tr>")
        blocks.append(
            f'<h2 class="year-head" data-year="{y}">{y}<span class="year-n"> · {len(yd)} observations</span></h2>\n'
            f'<table class="days" data-year="{y}"><thead><tr><th>Date</th><th>Time (UT)</th>'
            f"<th class='hide-sm'>Observation</th><th>Time step</th><th class='hide-sm'>Channels</th>"
            f"<th>On the list because</th><th>Joint observations</th><th>Imaged</th></tr></thead>"
            f"<tbody>{''.join(trs)}</tbody></table>")
    (gallery / "js").mkdir(exist_ok=True)
    (gallery / "js" / "list.js").write_text(LIST_JS)
    shutil.copy2(FIGS / "bursts_list_overview.png", gallery / "media" / "bursts_list_overview.png")
    body = (f'<p class="kicker">Murchison Widefield Array</p>\n<h1>Solar radio bursts</h1>\n'
            f'<p class="lede">MWA Sun observations with signs of activity, 2014–2026: noise storms in the quiet-Sun '
            f'maps, bursts seen by e-Callisto, Learmonth and ASSA, STIX flares, GOES flares, and the events of the '
            f'October 2026 burst work. Each row gives the observation\'s time span and native time step, why it is '
            f'on the list, the other instruments that saw something at the time, and what of it has been imaged '
            f'already. The bursts pipeline images each day at the native time step in Stokes I, Q, U, V and gives '
            f'every burst an ID and a label: solar, instrumental or unclassified.</p>\n'
            f'<div class="stats"><div><b>{n}</b><span>observations</span></div>'
            f'<div><b>{cnt["goes"]}</b><span>GOES C or above during</span></div>'
            f'<div><b>{cnt["stix"]}</b><span>with a STIX flare</span></div>'
            f'<div><b>{cnt["ecal"]}</b><span>with an e-Callisto burst</span></div>'
            f'<div><b>{cnt["imaged"]}</b><span>imaged already</span></div>'
            f'<div><b>{cnt["done"]}</b><span>bursts pipeline done</span></div></div>\n'

            + done_grid(srt_days, IM, MED) +
            f'<h2 class="section">The list</h2>\n'
            f'<div class="figure"><img src="media/bursts_list_overview.png" alt="The list by year and reason"></div>\n'
            f'<p class="caption">The list by year and by the reason it is on the list.</p>\n'
            f'<div class="toolbar"><input type="search" id="q" placeholder="Search date, observation, instrument, reason" '
            f'autocomplete="off">{"".join(chips)}</div>\n' + "\n".join(blocks)
            + '\n<p class="note">Time step and channels: the archive\'s native values (MWA TAP). GOES: NOAA SWPC flare '
              'list via HEK; "(±1 h)" means within an hour of the observation, not during it. STIX and e-Callisto: '
              'the STIX-MWA overlap tables (October 2026). Learmonth and ASSA: counted for the noon scans only.</p>'
              '<script src="js/list.js"></script>')
    (gallery / "index.html").write_text(page("Solar radio bursts", body, ".", "index.html"))


def main(gallery: Path) -> None:
    import json
    days = list(csv.DictReader(open(LIST)))
    J = json.load(open(JOINT))
    products = board_products()
    runs = _flare_runs()
    (gallery / "media" / "october").mkdir(parents=True, exist_ok=True)
    for pr in products:                       # thumbnails used on the list and day pages
        f = BOARD / "img" / f"{pr['product']}_euv.png"
        if f.exists():
            shutil.copy2(f, gallery / "media" / "october" / f.name)
    IM = {d["obs_id"]: imaged(d["obs_id"], d, J.get(d["obs_id"], {}), products, runs, gallery) for d in days}
    fcap = _flare_captions()
    MED = {d["obs_id"]: media_of(d["obs_id"], J.get(d["obs_id"], {}), fcap) for d in days}
    srt = sorted(days, key=lambda d: d["starttime_utc"])
    ids = {d["obs_id"] for d in days}
    for i, d in enumerate(srt):
        day_page(gallery, d["obs_id"], d, J.get(d["obs_id"], {}), IM[d["obs_id"]],
                 srt[i - 1] if i else None, srt[i + 1] if i + 1 < len(srt) else None, MED[d["obs_id"]])
    for p in (gallery / "o").glob("*.html"):
        if p.stem not in ids:
            p.unlink()
    list_page(gallery, days, J, IM, MED)
    data_page(gallery, days)
    done = {o for o in ids if bursts_of(o)}
    october(gallery, days)
    board(gallery)
    flares(gallery)
    stix(gallery)
    # deep dives
    dds.DIVES = [(s, d, t, o, f) for s, d, t, o, f in DIVES]
    media = gallery / "media" / "deepdive"
    (gallery / "dd").mkdir(exist_ok=True)
    items = []
    for slug, doc, title, obsids, finding in DIVES:
        md = (REPO / "docs" / doc).read_text()
        pages = " · ".join(f'<a href="../o/{o}.html">{o}</a>' for o in obsids)
        body = (f'<p class="note">Deep dive. Observation: {pages}. Source: <a href="{GH}{doc}">docs/{doc}</a>.</p>\n'
                + dds.convert(md, media, slug))
        (gallery / "dd" / f"{slug}.html").write_text(page(f"Deep dive: {title}", body, ".."))
        items.append(f'<li><p><a href="dd/{slug}.html"><strong>{html.escape(title)}</strong></a><br>'
                     f'{html.escape(finding)}</p></li>')
    body = ('<h1>Deep dives</h1>\n<p class="lede">When a burst result looks odd, we follow it step by step until we '
            f'know whether it is the Sun or the instrument (<a href="{GH}deep-dive-template.md">method</a>).</p>\n'
            "<ul>" + "".join(items) + "</ul>")
    (gallery / "deepdives.html").write_text(page("Deep dives", body, ".", "deepdives.html"))
    print("wrote", gallery, len(days), "observations,", len(done), "processed,",
          sum(bool(v) for v in IM.values()), "imaged already,", len(DIVES), "deep dives")


def october(gallery: Path, days: list[dict]) -> None:
    """The October 2026 board products, as they were made (4 s or 2 s, one channel, Stokes I)."""
    import json
    med = gallery / "media" / "october"
    med.mkdir(parents=True, exist_ok=True)
    shutil.copy2(FIGS / "october_bursts_contact.png", med)
    b = json.load(open(BOARD / "board.json"))
    ev = {e["sun"]: e for e in b["events"]}
    secs = []
    for pr in sorted(board_products(), key=lambda p: p["product"]):
        name, e = pr["product"], ev.get(pr["sun"], {})
        imgs = []
        for suf, cap in (("_full", "map"), ("_euv", "map on AIA"), ("_spectrum", "dynamic spectrum")):
            f = BOARD / "img" / f"{name}{suf}.png"
            if f.exists():
                shutil.copy2(f, med / f.name)
                imgs.append(f'<figure style="display:inline-block;width:32%;margin:0 0.5% 0 0">'
                            f'<img loading="lazy" src="media/october/{f.name}"><figcaption>{cap}</figcaption></figure>')
        mov = BOARD / "movies" / f"{name}.mp4"
        if mov.exists():
            shutil.copy2(mov, med / mov.name)
            imgs.append(f'<video controls preload="none" style="max-width:100%" src="media/october/{mov.name}"></video>')
        if not imgs:
            continue
        t = e.get("burst_type")
        secs.append(f'<h3 id="{name}">{e.get("date", "")} {("type " + t) if t else ""} · MWA {pr["sun"]}, '
                    f'{name.split("_", 1)[1]} · {pr["state"]}</h3>\n<p class="note">{html.escape(pr.get("trange", ""))}, '
                    f'{pr.get("tres", "")} s, calibrator {pr.get("cal", "")}</p>\n' + "".join(imgs))
    for f in ("archive_overview.png", "context_1419137296_zoom.png"):
        if (BOARD / "img" / f).exists():
            shutil.copy2(BOARD / "img" / f, med / f)
    evs = [d for d in days if d["group"] == "burst_event"]
    trs = "".join(f'<tr><td>{d["obs_id"]}</td><td>{d["starttime_utc"][:16].replace("T", " ")}</td>'
                  f'<td>{html.escape(d["evidence"] or "")}</td></tr>' for d in sorted(evs, key=lambda d: d["starttime_utc"]))
    body = ('<h1>October 2026 burst work (Perth)</h1>\n<p class="lede">The burst events imaged in October 2026 '
            '(the "MWA Image Board"), shown as they were made: one channel at the burst peak, 4 s or 2 s, '
            'Stokes I, P-AIRCARS. The bursts pipeline will redo them at the native time step in all channels. '
            'The products are also in the <a href="board/index.html">image board</a>, with frames and the verdict.</p>\n'
            '<figure><img src="media/october/october_bursts_contact.png"><figcaption>One map per event.</figcaption></figure>\n'
            '<figure><img src="media/october/archive_overview.png"><figcaption>The events in the MWA archive.</figcaption></figure>\n'
            + "".join(f'<p class="note">Not shown: {n}, because {html.escape(why)}.</p>\n'
                      for n, why in WITHDRAWN.items())
            + f'<h2>Products ({len(secs)})</h2>\n' + "\n".join(secs)
            + f'<h2>The {len(evs)} observations of the October candidates</h2><table><tr><th>obsid</th>'
              f'<th>start (UTC)</th><th>evidence</th></tr>{trs}</table>')
    (gallery / "october.html").write_text(page("October 2026 burst work", body, ".", "october.html"))


def board(gallery: Path) -> None:
    """The MWA Image Board of October 2026, as a read-only copy (board/). Verdicts and requests
    still go through the local board server (~/mwa-board, port 8793)."""
    out = gallery / "board"
    if out.exists():
        shutil.rmtree(out)
    out.mkdir()
    import json
    for f in ("index.html", "board.json", "judgements.json"):
        if (BOARD / f).exists():
            shutil.copy2(BOARD / f, out / f)
    b = json.load(open(out / "board.json"))             # withdrawn products leave the copy
    b["products"] = [p for p in b["products"] if p["product"] not in WITHDRAWN]
    (out / "board.json").write_text(json.dumps(b))
    j = json.load(open(out / "judgements.json"))
    (out / "judgements.json").write_text(json.dumps({k: v for k, v in j.items() if k not in WITHDRAWN}))
    for d in ("img", "movies", "data"):
        shutil.copytree(BOARD / d, out / d, ignore=shutil.ignore_patterns("*.stamp", *(f"{n}*" for n in WITHDRAWN)))
    t = (out / "index.html").read_text()
    note = ('<p style="font:14px sans-serif;margin:8px 16px">Part of the <a href="../index.html">bursts '
            'gallery</a>. Read-only copy of the MWA Image Board.</p>')
    t = re.sub(r"(<body[^>]*>)", lambda m: m.group(1) + "\n" + note, t, count=1) if "<body" in t \
        else re.sub(r"(<main[^>]*>)", lambda m: note + "\n" + m.group(1), t, count=1)
    # without the board server: show the verdicts from judgements.json, read-only
    old = 'if (!db) { $("#dbnote").textContent = "Verdicts and requests are stored only when the page is opened in claude.ai, signed in."; render(); return; }'
    assert old in t, "board page changed: update bursts_site.board()"
    t = t.replace(old, 'if (!db) { try { judg = await fetch("judgements.json").then(r => r.json()); } catch { judg = {}; } '
                       '$("#dbnote").textContent = "Read-only copy: verdicts as of the October board; new verdicts go '
                       'through the local board server."; stats(); render(); return; }')
    (out / "index.html").write_text(t)


def flares(gallery: Path) -> None:
    """The 30 Sep 2022 flare gallery (formerly i4Ds/mwa-flares), moved in as flares/."""
    out = gallery / "flares"
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(FLARES, out, ignore=shutil.ignore_patterns(".git", "README.md"))
    for p in out.glob("*.html"):
        t = p.read_text()
        t = re.sub(r'<a href="https://github.com/i4Ds/mwa-flares">Flares</a>', '<a href="../index.html">Bursts</a>', t)
        t = re.sub(r"<div>(<strong>Flares</strong>|<a href=\"index.html\">Flares</a>)",
                   r'<div><a href="../index.html">Solar radio bursts</a> · \1', t, count=1)
        t = t.replace('<main', '<p class="note wrap-wide">Part of the <a href="../index.html">bursts gallery</a> '
                      '(formerly i4Ds/mwa-flares).</p>\n<main', 1)
        p.write_text(t)


def _table(f: Path, n: int = 15) -> str:
    rows = list(csv.reader(open(f)))
    if not rows:
        return ""
    th = "".join(f"<th>{html.escape(c)}</th>" for c in rows[0])
    tr = "".join("<tr>" + "".join(f"<td>{html.escape(c[:60])}</td>" for c in r) + "</tr>" for r in rows[1:n + 1])
    more = f'<p class="note">{len(rows) - 1} rows; first {min(n, len(rows) - 1)} shown. ' \
           f'<a href="media/stix/{f.parent.name}/{f.name}">{f.name}</a></p>'
    return f'<div style="overflow-x:auto"><table><tr>{th}</tr>{tr}</table></div>{more}'


def stix(gallery: Path) -> None:
    """The results of i4Ds/STIX-MWA (_results): STIX flares and e-Callisto bursts during MWA observations.
    The code stays in STIX-MWA; the results are shown here."""
    import mistune
    md = mistune.create_markdown(plugins=["table"])
    med = gallery / "media" / "stix"
    if med.exists():
        shutil.rmtree(med)
    shutil.copytree(STIXMWA, med, ignore=shutil.ignore_patterns("*.zip", "README.md"))
    parts = ['<h1>STIX flares and e-Callisto bursts during MWA observations</h1>\n<p class="lede">Results of the '
             'STIX-MWA work (October 2026; code in <a href="https://github.com/i4Ds/STIX-MWA">i4Ds/STIX-MWA</a>). '
             'They feed the bursts list (groups "STIX flare" and "e-Callisto burst").</p>']
    for d, tables in (("mwa_stix_overlap", ["best_candidates_M_X_earth_archived.csv", "stix_flares_with_mwa.csv"]),
                      ("ecallisto_mwa_bursts", ["top_bursts.csv", "burst_ranking.csv"]),
                      ("my_mwa_obs", ["mwa_g0002_MX_flare_candidates.csv", "mwa_obs_inventory.csv"])):
        rd = STIXMWA / d / "README.md"
        txt = rd.read_text() if rd.exists() else f"# {d}"
        txt = re.sub(r"`([\w./-]+\.png)`", lambda m: f"`{m.group(1)}`", txt)
        parts.append(f'<section id="{d}">' + md(txt))
        for png in sorted((STIXMWA / d).glob("*.png")):
            parts.append(f'<figure><img loading="lazy" src="media/stix/{d}/{png.name}"><figcaption>{png.name}</figcaption></figure>')
        for t in tables:
            if (STIXMWA / d / t).exists():
                parts.append(f"<h3>{t}</h3>" + _table(STIXMWA / d / t))
        parts.append("</section>")
    parts.append('<h2>30 Sep 2022 flare: e-Callisto spectrogram</h2>')
    for f in ("flare_20220930_spectrogram.png", "flare_20220930_spectrogram_mwa.png"):
        parts.append(f'<figure><img loading="lazy" src="media/stix/plots/{f}"><figcaption>{f}</figcaption></figure>')
    for sub, title in (("spectrograms_and_light_curves_G0002_vfe_true", "G0002 flares: spectrograms and light curves (visible from Earth)"),
                       ("spectrograms_and_light_curves_G0002_vfe_false", "G0002 flares: spectrograms and light curves (not visible from Earth)"),
                       ("stix", "STIX images")):
        fs = sorted((STIXMWA / "plots" / sub).rglob("*.png"))
        parts.append(f"<h2>{title} ({len(fs)})</h2><div>" + "".join(
            f'<a href="media/stix/plots/{f.relative_to(STIXMWA / "plots").as_posix()}"><img loading="lazy" '
            f'style="width:24%;margin:0.3%" title="{html.escape(f.stem)}" '
            f'src="media/stix/plots/{f.relative_to(STIXMWA / "plots").as_posix()}"></a>' for f in fs) + "</div>")
    vids = sorted((STIXMWA / "mwa_vids").rglob("*.mp4"))
    parts.append(f'<h2 id="movies">MWA movies ({len(vids)})</h2>' + "".join(
        f'<figure><video controls preload="none" style="max-width:100%" '
        f'src="media/stix/mwa_vids/{v.relative_to(STIXMWA / "mwa_vids").as_posix()}"></video>'
        f'<figcaption>{html.escape(v.stem)}</figcaption></figure>' for v in vids))
    (gallery / "stix.html").write_text(page("STIX and e-Callisto", "\n".join(parts), ".", "stix.html"))


if __name__ == "__main__":
    main(Path(sys.argv[1]).expanduser())
