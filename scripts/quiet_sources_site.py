#!/usr/bin/env python3
"""Show the quiet-Sun pipeline's archive registry on the gallery (../mwa-quiet-sun).

The registry lives on calculon in ~/qs/sources/<tar>.json (written by qs locate,
scripts/calculon/qs/steps.py). This script copies those files, then writes:

  data.html            every archive the pipeline has looked at, one row each;
  o/<obsid>.html       a "Data" section with the archives of the Sun and of its
                       calibrator (between <!-- sources:start/end --> markers);
  the "Data" link in the top bar of every page.

    python scripts/quiet_sources_site.py [--no-fetch] [GALLERY]

GALLERY defaults to ../mwa-quiet-sun next to this repository.
"""
from __future__ import annotations

import csv
import html
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
LOCAL = REPO / "data" / "qs_sources"
CATALOGUE = REPO / "configs" / "quiet" / "quiet_noon_2013_2015.csv"
START, END = "<!-- sources:start -->", "<!-- sources:end -->"


def fetch() -> None:
    LOCAL.mkdir(parents=True, exist_ok=True)
    subprocess.run(["rsync", "-a", "--include=*.json", "--exclude=*", "calculon:qs/sources/", f"{LOCAL}/"],
                   check=True)


def load() -> list[dict]:
    return [json.loads(f.read_text()) for f in sorted(LOCAL.glob("*.json"))]


def calibrators() -> dict[str, tuple[str, str]]:
    """Sun obsid -> (calibrator obsid, calibrator name), from the catalogue."""
    out = {}
    for r in csv.DictReader(open(CATALOGUE)):
        if r.get("cal_obs_id"):
            out[str(int(float(r["obs_id"])))] = (str(int(float(r["cal_obs_id"]))), r.get("cal_name") or "")
    return out


def yesno(v) -> str:
    return {True: "off", False: "on"}.get(v, "not checked")


def fmt_res(i: dict) -> tuple[str, str]:
    t = f"{i['int_s']:g} s" if i.get("int_s") is not None else "not checked"
    f = f"{i['chan_khz']:g} kHz" if i.get("chan_khz") is not None else "not checked"
    return t, f


def row(r: dict, role: str | None = None, date_link: str | None = None) -> str:
    i = r.get("info") or {}
    t, f = fmt_res(i)
    pairs = i.get("pairs") or []
    tar = Path(r["tar"])
    job = tar.name.split("_")[1] if tar.name.count("_") >= 2 else ""
    cells = []
    if date_link:
        cells.append(date_link)
    if role:
        cells.append(role)
    cells += [f'<span class="mono">{html.escape(r.get("obsid", ""))}</span>',
              f'<span class="mono">{job}</span>',
              f'{r.get("size", 0) / 1e9:.1f} GB',
              t, f, f"AOFlagger {yesno(i.get('no_rfi'))}",
              str(len(pairs)) if pairs else "not listed",
              f'<span class="mono">{html.escape(tar.name)}</span>']
    return "<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>"


HEAD = ("<th>Observation</th><th>ASVO job</th><th>Size</th><th>Integration</th><th>Channel</th>"
        "<th>Flagging</th><th>Pairs</th><th>Archive</th>")


def page_title(gallery: Path, obsid: str) -> str | None:
    p = gallery / "o" / f"{obsid}.html"
    if not p.exists():
        return None
    m = re.search(r"<title>(.*?) · Quiet Sun</title>", p.read_text())
    return m.group(1) if m else None


def write_data_page(gallery: Path, recs: list[dict], cals: dict) -> None:
    cal_of = {c: s for s, (c, _) in cals.items()}
    rows = []
    for r in sorted(recs, key=lambda r: (cal_of.get(r.get("obsid"), r.get("obsid", "")),
                                         r.get("obsid") in cal_of, r.get("tar", ""))):
        o = r.get("obsid", "")
        sun = o if o in cals or page_title(gallery, o) else cal_of.get(o, o)
        title = page_title(gallery, sun)
        link = f'<a class="date" href="o/{sun}.html">{html.escape(title)}</a>' if title else ""
        role = "Sun" if o == sun else f"calibrator {html.escape(cals.get(sun, ('', ''))[1])}"
        rows.append(row(r, role, link))
    src = (gallery / "runs.html").read_text()
    head = src[: src.index("<main")]
    head = re.sub(r"<title>.*?</title>", "<title>Data · Quiet Sun</title>", head)
    head = head.replace("<strong>Runs</strong>", '<a href="./runs.html">Runs</a>')
    head = head.replace('<a href="./data.html">Data</a>', "<strong>Data</strong>")
    foot = src[src.index("</main>"):]
    body = (
        '<main class="wrap-wide">\n<p class="kicker">MWA</p>\n<h1>Data</h1>\n'
        '<p class="note">Every archive the quiet-Sun pipeline has looked at, with what it found inside: '
        "time and frequency resolution, whether AOFlagger was on in the ASVO conversion, and how many "
        "channel pairs it holds. Archives are in {folders} on calculon. The pipeline keeps this "
        "list there too (~/qs/sources), so an archive "
        "is opened only once. It uses an archive only with AOFlagger off and the recipe resolution, or "
        "an exception named for that observation.</p>\n"
        .replace("{folders}", " and ".join(sorted({html.escape(str(Path(r["tar"]).parent)) for r in recs})))
        + f'<table class="days">\n<thead><tr><th>Day</th><th>Role</th>{HEAD}</tr></thead>\n<tbody>\n'
        + "\n".join(rows) + "\n</tbody>\n</table>\n")
    (gallery / "data.html").write_text(head + body + foot)


def write_obs_sections(gallery: Path, recs: list[dict], cals: dict) -> int:
    by = {}
    for r in recs:
        by.setdefault(r.get("obsid", ""), []).append(r)
    n = 0
    for p in sorted((gallery / "o").glob("*.html")):
        sun = p.stem
        cal, cname = cals.get(sun, ("", ""))
        rows = [row(r, "Sun") for r in by.get(sun, [])] + [row(r, f"calibrator {html.escape(cname)}")
                                                            for r in by.get(cal, [])]
        s = p.read_text()
        s = re.sub(re.escape(START) + ".*?" + re.escape(END) + "\n?", "", s, flags=re.S)
        if rows:
            block = (f'{START}\n<h2 class="section">Data</h2>\n<table class="days">\n'
                     f"<thead><tr><th>Role</th>{HEAD}</tr></thead>\n<tbody>\n" + "\n".join(rows)
                     + '\n</tbody>\n</table>\n<p class="note">Archives the pipeline has looked at, '
                     'from its list on calculon (<a href="../data.html">all archives</a>).</p>\n'
                     f"{END}\n")
            s = s.replace('<div class="pager">', block + '<div class="pager">', 1)
            n += 1
        p.write_text(s)
    return n


def add_nav(gallery: Path) -> None:
    for p in [*gallery.glob("*.html"), *(gallery / "o").glob("*.html")]:
        s = p.read_text()
        if "data.html" in s.split("</nav>")[0]:
            continue
        pre = "../" if p.parent.name == "o" else "./"
        for runs in (f'<a href="{pre}runs.html">Runs</a>', "<strong>Runs</strong>"):
            if runs in s:
                s = s.replace(runs, runs + f'\n    &ensp;<a href="{pre}data.html">Data</a>', 1)
                break
        p.write_text(s)


def main() -> int:
    args = [a for a in sys.argv[1:] if a != "--no-fetch"]
    gallery = Path(args[0]) if args else REPO.parent / "mwa-quiet-sun"
    if "--no-fetch" not in sys.argv:
        fetch()
    recs = load()
    cals = calibrators()
    add_nav(gallery)
    write_data_page(gallery, recs, cals)
    n = write_obs_sections(gallery, recs, cals)
    print(f"{len(recs)} archives; data.html written; Data section on {n} observation pages")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
