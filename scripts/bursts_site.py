#!/usr/bin/env python3
"""The bursts gallery (i4Ds/mwa-bursts), built from this repo.

Writes into a checkout of the gallery:

  index.html            the bursts list (configs/active/active_days.csv), one row per observation,
                        with the day's burst counts once the bursts pipeline has processed it
  o/<obsid>.html        one page per processed day: burst maps, dynamic spectrum, burst table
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
FLARES = Path.home() / "Projects" / "mwa-flares"         # 30 Sep 2022 flare gallery
STIXMWA = Path.home() / "Projects" / "STIX-MWA" / "_results"   # STIX-MWA results (code stays there)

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
]


def page(title: str, body: str, root: str, current: str = "") -> str:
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
<style>main table{{border-collapse:collapse;font-size:0.88em;margin:0.8em 0}}main td,main th{{border:1px solid #ccc;padding:3px 7px;vertical-align:top}}main img{{max-width:100%}}main code{{font-size:0.9em}}tr.done td{{background:#eef6ee}}.toolbar select{{font:inherit}}</style>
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
  </div>
</nav>
<main class="wrap-wide">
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


def day_page(gallery: Path, obsid: str, row: dict) -> bool:
    rows = bursts_of(obsid)
    figs = sorted((FIGS / obsid).glob("*.png")) if (FIGS / obsid).exists() else []
    if not rows and not figs:
        return False
    med = gallery / "media" / obsid
    med.mkdir(parents=True, exist_ok=True)
    blocks = []
    for f in figs:
        shutil.copy2(f, med / f.name)
        cap = (FIGS / obsid / (f.stem + ".txt"))
        cap = cap.read_text().strip() if cap.exists() else ""
        blocks.append(f'<figure><img src="../media/{obsid}/{f.name}" alt="{html.escape(f.stem)}">'
                      f'<figcaption>{html.escape(cap)}</figcaption></figure>')
    n = {k: sum(r["origin"] == k for r in rows) for k in ("solar", "instrumental", "unclassified")}
    ev = len({r["event_id"] for r in rows if r["origin"] == "solar"})
    head = ["burst_id", "t_peak", "duration_s", "freq_mhz", "tb_peak_mk", "flux_sfu", "vi", "origin", "note"]
    names = ["burst", "peak (UTC)", "duration (s)", "MHz", "T_B (MK)", "flux (SFU)", "V/I", "origin", "note"]
    trs = "".join("<tr>" + "".join(f"<td>{html.escape(str(r.get(h, '')))}</td>" for h in head) + "</tr>"
                  for r in sorted(rows, key=lambda r: (r["t_peak"], float(r["freq_mhz"]))))
    dives = [f'<a href="../dd/{s}.html">{html.escape(t)}</a>' for s, _, t, obs, _ in DIVES if obsid in obs]
    body = (f'<p class="kicker">{row["starttime_utc"][:10]} · obsid {obsid}</p>\n'
            f'<h1>{row["starttime_utc"][:16].replace("T", " ")} UTC</h1>\n'
            f'<dl><dt>On the list because</dt><dd>{html.escape(GROUPS.get(row["group"], row["group"]))}: '
            f'{html.escape(row["evidence"] or "")}</dd>'
            f'<dt>Calibrator</dt><dd>{row["cal_name"]} ({row["cal_obs_id"]})</dd>'
            f'<dt>GOES (1 h)</dt><dd>{row["goes_max_class_1h"] or "–"}</dd>'
            f'<dt>Bursts</dt><dd>{n["solar"]} solar in {ev} events, {n["unclassified"]} unclassified, '
            f'{n["instrumental"]} instrumental</dd></dl>\n'
            + (f'<p class="note">Deep dive: {" · ".join(dives)}.</p>\n' if dives else "")
            + "\n".join(blocks)
            + (f"<h2>Burst catalogue</h2><table><tr>{''.join(f'<th>{x}</th>' for x in names)}</tr>{trs}</table>"
               if rows else ""))
    (gallery / "o").mkdir(exist_ok=True)
    (gallery / "o" / f"{obsid}.html").write_text(page(f"Bursts {row['starttime_utc'][:10]}", body, ".."))
    return True


def main(gallery: Path) -> None:
    days = list(csv.DictReader(open(LIST)))
    done = {d["obs_id"] for d in days if day_page(gallery, d["obs_id"], d)}
    for p in (gallery / "o").glob("*.html") if (gallery / "o").exists() else []:
        if p.stem not in done:          # current results only
            p.unlink()
    # list page
    shutil.copy2(FIGS / "bursts_list_overview.png", (gallery / "media").mkdir(exist_ok=True) or gallery / "media")
    trs = []
    for d in sorted(days, key=lambda d: d["starttime_utc"]):
        o = d["obs_id"]
        rows = bursts_of(o)
        b = (f'{sum(r["origin"] == "solar" for r in rows)} solar / {len(rows)}' if o in done else "")
        link = f'<a href="o/{o}.html">{o}</a>' if o in done else o
        trs.append(f'<tr class="{"done" if o in done else ""}" data-g="{d["group"]}"><td>{link}</td>'
                   f'<td>{d["starttime_utc"][:16].replace("T", " ")}</td><td>{GROUPS.get(d["group"], d["group"])}</td>'
                   f'<td>{d["goes_max_class_1h"]}</td><td>{d["cal_name"]}</td><td>{b}</td></tr>')
    opts = "".join(f'<option value="{k}">{v}</option>' for k, v in GROUPS.items())
    nproc = len(done)
    body = (f'<p class="kicker">Murchison Widefield Array</p><h1>Solar radio bursts</h1>\n'
            f'<p class="lede">MWA Sun observations with signs of activity: noise storms in the quiet-Sun maps, '
            f'bursts in radio catalogues and e-Callisto, STIX flares, GOES activity, and the events of the '
            f'October 2026 burst work. Each processed day is imaged at the native time step (0.25 s on '
            f'Phase III) in Stokes I, Q, U, V; every burst gets an ID and is labelled solar, instrumental '
            f'or unclassified with the test that decided it.</p>\n'
            f'<div class="stats"><div><b>{len(days)}</b><span>observations</span></div>'
            f'<div><b>{nproc}</b><span>processed</span></div></div>\n'
            f'<figure><img src="media/bursts_list_overview.png" alt="list overview"></figure>\n'
            f'<div class="toolbar">Show: <select onchange="for(const r of document.querySelectorAll(\'tr[data-g]\'))'
            f'r.style.display=(!this.value||r.dataset.g==this.value)?\'\':\'none\'"><option value="">all</option>'
            f'{opts}</select></div>\n'
            f'<table><tr><th>obsid</th><th>start (UTC)</th><th>on the list because</th><th>GOES (1 h)</th>'
            f'<th>calibrator</th><th>bursts</th></tr>{"".join(trs)}</table>')
    (gallery / "index.html").write_text(page("Solar radio bursts", body, ".", "index.html"))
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
        pages = " · ".join(f'<a href="../o/{o}.html">{o}</a>' if o in done else o for o in obsids)
        body = (f'<p class="note">Deep dive. Observation: {pages}. Source: <a href="{GH}{doc}">docs/{doc}</a>.</p>\n'
                + dds.convert(md, media, slug))
        (gallery / "dd" / f"{slug}.html").write_text(page(f"Deep dive: {title}", body, ".."))
        items.append(f'<li><p><a href="dd/{slug}.html"><strong>{html.escape(title)}</strong></a><br>'
                     f'{html.escape(finding)}</p></li>')
    body = ('<h1>Deep dives</h1>\n<p class="lede">When a burst result looks odd, we follow it step by step until we '
            f'know whether it is the Sun or the instrument (<a href="{GH}deep-dive-template.md">method</a>).</p>\n'
            "<ul>" + "".join(items) + "</ul>")
    (gallery / "deepdives.html").write_text(page("Deep dives", body, ".", "deepdives.html"))
    print("wrote", gallery, len(days), "observations,", len(done), "day pages,", len(DIVES), "deep dives")


def october(gallery: Path, days: list[dict]) -> None:
    """The October 2026 board products, as they were made (4 s or 2 s, one channel, Stokes I)."""
    import json
    med = gallery / "media" / "october"
    med.mkdir(parents=True, exist_ok=True)
    shutil.copy2(FIGS / "october_bursts_contact.png", med)
    b = json.load(open(BOARD / "board.json"))
    ev = {e["sun"]: e for e in b["events"]}
    secs = []
    for pr in sorted(b["products"], key=lambda p: p["product"]):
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
            f'<h2>Products ({len(secs)})</h2>\n' + "\n".join(secs)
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
    for f in ("index.html", "board.json", "judgements.json"):
        if (BOARD / f).exists():
            shutil.copy2(BOARD / f, out / f)
    for d in ("img", "movies", "data"):
        shutil.copytree(BOARD / d, out / d, ignore=shutil.ignore_patterns("*.stamp"))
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
    parts.append(f"<h2>MWA movies ({len(vids)})</h2>" + "".join(
        f'<figure><video controls preload="none" style="max-width:100%" '
        f'src="media/stix/mwa_vids/{v.relative_to(STIXMWA / "mwa_vids").as_posix()}"></video>'
        f'<figcaption>{html.escape(v.stem)}</figcaption></figure>' for v in vids))
    (gallery / "stix.html").write_text(page("STIX and e-Callisto", "\n".join(parts), ".", "stix.html"))


if __name__ == "__main__":
    main(Path(sys.argv[1]).expanduser())
