#!/usr/bin/env python3
"""Deep dives in the quiet-Sun gallery.

Writes into a checkout of the gallery (i4Ds/mwa-quiet-sun):

  deepdives.html             list of the deep dives, newest first
  dd/<slug>.html             one page per deep dive, from docs/deepdive-*.md
  media/deepdive/<file>      the figures the docs show

and, on every page of the gallery, a "Deep dives" link in the top bar, and on each
observation page that has a deep dive, a link to it under the facts. Running it
again replaces what it wrote before.

    python scripts/deepdive_site.py ~/Projects/mwa-quiet-sun
"""
from __future__ import annotations

import html
import re
import shutil
import sys
from pathlib import Path

import mistune

REPO = Path(__file__).resolve().parents[1]
GH = "https://github.com/i4Ds/solar-burst-multiview/blob/main/docs/"

# slug, doc, title, observation pages it belongs to, one-line finding
DIVES = [
    ("phase3-paircars-test", "p3test-walkthrough.md",
     "Does P-AIRCARS work on Phase III data? (21 Nov 2024, 7 Oct 2025)", ["1416196816", "1443844816"],
     "Calibrated with the calibrator alone, 7 October 2025 shows the quiet disk plus one limb source. "
     "P-AIRCARS applies calibrator solutions by antenna number, and the Sun scan (184 tiles) and calibrator "
     "(256) are numbered differently: 56 tiles get another tile's solution, and self-calibration then keeps "
     "only the limb source. A P-AIRCARS rerun with the calibrator tables matched by tile name gives the disk "
     "back at 88, 154 and 226 MHz (share within 3 arcmin of the peak 49 % -> 21 % at 153.5 MHz). "
     "21 November 2024, same tiles in both scans, works."),
    ("storm-days", "deepdive-storm-days.md", "Noise-storm days: solar or instrumental test failures",
     ["1416628816", "1418529616", "1111376776"],
     "Most failures on 18 Dec 2024 and 26 Mar 2015 are instrumental: broken maps at 239-289 MHz, low dynamic "
     "range with no storm, Q/U following V, pair scale errors up to 3.5x, |V| > I on 2024-2026 days. From the "
     "Sun: the storm hides the quiet disk (I01, I02, I07 at 192-226 MHz) and bursts (I01, I05, I06 at "
     "133-161 MHz). Four test fixes proposed."),
    ("dec1-2015-3c444", "dec1-3c444-walkthrough.md", "1 December 2015: calibrating with 3C444",
     ["1132976944"],
     "3C444 instead of Cen A works at 79-125 and 160 MHz, fails at 131-146 MHz and above 175 MHz. "
     "The Sun, 81 degrees away and missing from the sky model, shines into the 3C444 scan exactly at "
     "those frequencies (likely through a tile grating lobe and sidelobes, not confirmed), and the "
     "bandpass absorbs it: gains 5-34 times too large."),
    ("dec1-2015-crossphase", "deepdive-dec1-2015-crossphase.md",
     "1 December 2015: cross-hand phase at 196-241 MHz", ["1132976944"],
     "The Cen A cross-hand phase jumps by 30-150 degrees above 190 MHz, so the noise storm's V came "
     "out partly as U and with the wrong sign. Set to -11.3 degrees, U goes to 0 and V is positive "
     "at all frequencies. The pipeline now checks the phase on the Sun (fix F25)."),
    ("jul12-sep17-2014", "deepdive-jul12-sep17-2014.md", "12 July and 17 September 2014",
     ["1089174016", "1094959208", "1133581016"],
     "17 September is a noise storm that NOAA does not list. 12 July is mostly quiet, with a "
     "compact source off the west limb above 177 MHz; its 131.84 MHz swings come from narrowband interference, flagged in production since 29 December 2026. The calibrator interference test fails on "
     "unflagged edge channels, and on 12 July on a centre channel flagged one too low."),
    ("sep17-2014", "deepdive-sep17-2014.md", "17 September 2014, step by step", ["1094959208"],
     "Every P-AIRCARS step on 177.91 and 179.20 MHz. The two channels agree (ratio 0.94-0.97) until the "
     "polarisation (D) table; its normalisation raises the Y feed, doubles Stokes I and makes 179.20 MHz "
     "1.51 times brighter. Without D the final image has ratio 0.94. Why D raises Y is not confirmed."),
    ("oct15-2014", "deepdive-oct15-2014.md", "15 October 2014", ["1097380880"],
     "An active Sun: radio continuum and bursts during the whole scan (NOAA, Learmonth); two "
     "compact sources near NOAA 12187 and above 12192 behind the east limb."),
    ("aug27-2014", "deepdive-aug27-2014.md", "27 August 2014: all 12 bands, solar or instrumental",
     ["1093148224"],
     "A noise storm at the west limb and bursts at 04:18 (below 100 MHz) and 04:19:55 (150-240 MHz), "
     "all solar and kept. 79-99 MHz imaged after a P-AIRCARS uv-taper patch. 217.60 MHz is 10-18 % "
     "too faint: step by step, the leakage (D) correction makes it. The 217.60 MHz table is wrong: it also removes the "
     "noise storm's circular polarisation. The 216.31 MHz table on both, with the brightness restored, repairs both (test). Survey of all eight processed days: 34 of 169 leakage tables are suspicious, 28 of them on the four days with a strongly polarised source. The quality check now finds them and labels those maps instrumental."),
    ("mar26-2015", "deepdive-mar26-2015.md", "26 March 2015", ["1111376776"],
     "A polarised, variable compact source next to NOAA 2305 (noise storm, not confirmed). The "
     "Stokes V to U swap at 195.84 MHz came from the scattered 3C444 cross-hand phase; smoothing it "
     "across the band (fix F23) is now part of the pipeline."),
]
MARK = "<!-- deepdive-link -->"
NAV_DD = '&ensp;<a href="{root}/deepdives.html">Deep dives</a>'


def page(title: str, body: str, root: str, current: bool = False) -> str:
    src = (REPO / "scripts" / "quiet_sun_site.py").read_text()
    font = re.search(r'FONT = \((.*?)\)\n', src, re.S).group(1)
    font = "".join(re.findall(r'"([^"]*)"', font))
    dd = "<strong>Deep dives</strong>" if current else f'<a href="{root}/deepdives.html">Deep dives</a>'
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
<style>main table{{border-collapse:collapse;font-size:0.9em;margin:0.8em 0}}main td,main th{{border:1px solid #ccc;padding:3px 8px;vertical-align:top}}main img{{max-width:100%}}main code{{font-size:0.9em}}</style>
</head>
<body>
<nav class="top wrap-wide">
  <div><a href="{root}/index.html">Quiet Sun</a> · MWA 2013–2015</div>
  <div>
    <a href="{root}/images.html">Images</a>
    &ensp;<a href="{root}/runs.html">Runs</a>
    &ensp;<a href="{root}/data.html">Data</a>
    &ensp;{dd}
  </div>
</nav>
<main class="wrap">
{body}
</main>
<footer class="wrap-wide">
  Brightness temperature in million K. Sharma &amp; Oberoi 2020.
  <a href="https://github.com/i4Ds/mwa-quiet-sun">Quiet Sun</a> ·
  <a href="https://github.com/i4Ds/mwa-flares">Flares</a>
</footer>
</body>
</html>
"""


def convert(md: str, media: Path, slug: str) -> str:
    """Figures go to media/deepdive/<slug>/, so two deep dives never overwrite each other's files."""
    (media / slug).mkdir(parents=True, exist_ok=True)
    slugs = {doc: slug for slug, doc, *_ in DIVES}

    def img(m):
        alt, src = m.group(1), m.group(2)
        f = (REPO / "docs" / src).resolve()
        if f.exists():
            shutil.copy2(f, media / slug / f.name)
            src = f"../media/deepdive/{slug}/{f.name}"
        return f"![{alt}]({src})"

    def link(m):
        text, target = m.group(1), m.group(2)
        if re.match(r"https?:|#", target):
            return m.group(0)
        name = target.split("#")[0].split("/")[-1]
        if name in slugs:
            return f"[{text}]({slugs[name]}.html)"
        if name.endswith(".md"):
            return f"[{text}]({GH}{name})"
        return m.group(0)

    md = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", img, md)
    md = re.sub(r"(?<!!)\[([^\]]+)\]\(([^)]+)\)", link, md)
    return mistune.html(md) if not hasattr(mistune, "create_markdown") else \
        mistune.create_markdown(plugins=["table", "strikethrough"])(md)


def main(gallery: Path) -> None:
    media = gallery / "media" / "deepdive"
    media.mkdir(parents=True, exist_ok=True)
    (gallery / "dd").mkdir(exist_ok=True)
    items = []
    links: dict[str, list[str]] = {}
    for slug, doc, title, obsids, finding in DIVES:
        md = (REPO / "docs" / doc).read_text()
        days = " · ".join(f'<a href="../o/{o}.html">{o}</a>' for o in obsids)
        body = (f'<p class="note">Deep dive. Observation pages: {days}. '
                f'Source: <a href="{GH}{doc}">docs/{doc}</a>.</p>\n' + convert(md, media, slug))
        (gallery / "dd" / f"{slug}.html").write_text(page(f"Deep dive: {title}", body, ".."))
        items.append(f'<li><p><a href="dd/{slug}.html"><strong>{html.escape(title)}</strong></a><br>'
                     f'{html.escape(finding)}</p></li>')
        for o in obsids:
            links.setdefault(o, []).append(f'<a href="../dd/{slug}.html">{html.escape(title)}</a>')
    # one line per observation page, listing every deep dive of that day
    for o, ls in links.items():
        p = gallery / "o" / f"{o}.html"
        if not p.exists():
            continue
        s = p.read_text()
        s = re.sub(re.escape(MARK) + r".*?\n", "", s)
        s = s.replace("</dl>\n", f'</dl>\n{MARK}<p class="note">Deep dive{"s" if len(ls) > 1 else ""}: '
                                 + " · ".join(ls) + '.</p>\n', 1)
        p.write_text(s)
    intro = ('<h1>Deep dives</h1>\n<p class="lede">When a pipeline result looks odd, we follow it step by step '
             f'until we know the cause, as in the <a href="{GH}paircars-walkthrough-dec4.md">4 December 2015 '
             f'walkthrough</a> (method: <a href="{GH}deep-dive-template.md">deep-dive template</a>).</p>\n')
    (gallery / "deepdives.html").write_text(page("Deep dives", intro + "<ul>" + "".join(items) + "</ul>\n",
                                                 ".", current=True))
    # top bar of every other page
    for p in list(gallery.glob("*.html")) + list((gallery / "o").glob("*.html")):
        if p.name == "deepdives.html":
            continue
        s = p.read_text()
        if "deepdives.html" in s:
            continue
        root = ".." if p.parent.name == "o" else "."
        s2 = re.sub(r'(\n\s*&ensp;(?:<a href="[^"]*data\.html">Data</a>|<strong>Data</strong>))',
                    r"\1" + "\n    " + NAV_DD.format(root=root), s, count=1)
        if s2 != s:
            p.write_text(s2)
    # figures from before the per-slug folders: drop the ones no page uses any more
    used = "".join(p.read_text() for p in (gallery / "dd").glob("*.html"))
    for f in media.glob("*"):
        if f.is_file() and f"media/deepdive/{f.name}" not in used:
            f.unlink()
    print("wrote", gallery / "deepdives.html", "and", len(DIVES), "pages")


if __name__ == "__main__":
    main(Path(sys.argv[1]).expanduser())
