#!/usr/bin/env python3
"""Build the quiet-Sun comparison site from the noon catalogue: Phase I (2013–2015)
and Phase III (2024–2026).

Writes static HTML under site/quiet-sun/. Published as the private
i4Ds/mwa-quiet-sun repo. A day is mapped only when a figure already
exists on disk. Does not invent maps.
"""

from __future__ import annotations

import csv
import html
import json
import os
import re
import shutil
from datetime import datetime, timedelta
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import qs_page  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "configs/quiet/quiet_noon_2013_2015.csv"
PHASE3_CSV = ROOT / "configs/quiet/quiet_noon_phase3_2024_2026.csv"
GOES_CSV = ROOT / "configs/quiet/quiet_noon_2013_2015_goes.csv"
RADIO_CSV = ROOT / "configs/quiet/quiet_noon_radio.csv"
# Controller status, copied from calculon by scripts/qs_pull.py.
QS_STATUS = ROOT / "data/qs/status.json"
SITE = ROOT / "site/quiet-sun"
MEDIA = SITE / "media"
FIG = ROOT / "figures"
POINTING_DIR = FIG / "quiet2015" / "pointing"
POINTING_JSON = POINTING_DIR / "pointing.json"
# One JSON per obsid, exported from its DataLad dataset (scripts/datalad_trial/export_provenance.py).
PROV_DIR = ROOT / "configs/quiet/provenance"

# Sharma & Oberoi 2020 Fig. 4: not the noon pick that day.
FIG4_OBSID = "1133149192"
FIG4_NOON = "1133149792"
FIG4_START = "2015-12-03T03:39:44"
FIG4_DURATION_S = 296
FIG4_DATE = "2015-12-03"

# Noon-list status. Figure 4 is 1133149192 (03:39 UT). The catalogue row
# 1133149792 is the 03:49 noon pick; maps there are the 2020 SuperUniform
# FITS, not a CASA remake. 4 December 1133236216 has a CASA mean map.
WORK = {
    "1133149792": "mapped",
    "1133236216": "mapped",
    "1133581016": "mapped",
    "1111376776": "mapped",
    "1089174016": "mapped",
    "1093148224": "mapped",
    "1094959208": "mapped",
    "1097380880": "mapped",
    "1132976944": "mapped",
    "1100318424": "waiting",
    "1102911696": "waiting",
    "1061266152": "waiting",
}

FONT = (
    "https://fonts.googleapis.com/css2?"
    "family=Source+Serif+4:opsz,wght@8..60,400;8..60,600&"
    "family=Source+Sans+3:wght@400;500;600&display=swap"
)


def cal_id(raw: str) -> str:
    if not raw:
        return ""
    return str(int(float(raw)))


def _flags() -> tuple[dict[str, bool], dict[str, str]]:
    """GOES and radio quiet per obsid (both must hold), and the controller phase per obsid."""
    goes = {}
    for path in (GOES_CSV, PHASE3_CSV):
        if path.exists():
            goes.update({r["obs_id"]: r.get("goes_quiet") == "True" for r in csv.DictReader(path.open())})
    quiet = {}
    if RADIO_CSV.exists():
        for r in csv.DictReader(RADIO_CSV.open()):
            quiet[r["obs_id"]] = goes.get(r["obs_id"], False) and r.get("radio_quiet_scan_final") == "True"
    phase = {}
    if QS_STATUS.exists():
        phase = {o: r.get("phase", "") for o, r in json.loads(QS_STATUS.read_text())["days"].items()}
    return quiet, phase


# Pages generated from the controller's products, for every day that has them (André,
# 28 Dec 2026: the 2013–2015 test days showed old hand-made pages). Hand-written pages
# remain only for days the pipeline has not run (4 Dec 2015, the 3 Dec noon scan).
def generated(obsid: str) -> bool:
    return qs_page.available(obsid)


def day_status(obsid: str, phase: dict[str, str]) -> str:
    if generated(obsid):
        return "mapped"
    if obsid in WORK:
        return WORK[obsid]
    return "waiting" if phase.get(obsid) in ("fetching", "data", "ready", "processing") else "none"


def load_days() -> list[dict]:
    quiet, phase = _flags()
    rows = []
    for path in (CSV_PATH, PHASE3_CSV):
      with path.open() as f:
        for r in csv.DictReader(f):
            start = r["starttime_utc"].replace(".000Z", "").replace("Z", "")
            date = start[:10]
            rows.append(
                {
                    "obsid": r["obs_id"],
                    "date": date,
                    "start": start,
                    "duration_s": int(float(r["duration"])),
                    "obsname": r["obsname"],
                    "alt": float(r["sun_alt"]),
                    "ha": float(r["ha_h"]),
                    "cal_obsid": cal_id(r["cal_obs_id"]),
                    "cal_name": r["cal_name"] or " ",
                    "dt_cal": float(r["cal_dt_h"]) if r["cal_dt_h"] else None,
                    "year": date[:4],
                    "status": day_status(r["obs_id"], phase),
                    "quiet": quiet.get(r["obs_id"], False),
                    "cal_within_24h": bool(
                        r["cal_dt_h"] and abs(float(r["cal_dt_h"])) <= 24.0
                    ),
                    "interval": fmt_interval(start, int(float(r["duration"]))),
                    "heading": fmt_heading(
                        date, start, int(float(r["duration"]))
                    ),
                }
            )
    return rows


def e(s: object) -> str:
    return html.escape(str(s), quote=True)


def fmt_date(iso: str) -> str:
    return datetime.strptime(iso, "%Y-%m-%d").strftime("%-d %B %Y")


def fmt_date_short(iso: str) -> str:
    return datetime.strptime(iso, "%Y-%m-%d").strftime("%-d %b %Y")


def parse_start(iso: str) -> datetime:
    return datetime.strptime(iso, "%Y-%m-%dT%H:%M:%S")


def fmt_interval(start_iso: str, duration_s: int) -> str:
    t0 = parse_start(start_iso)
    t1 = t0 + timedelta(seconds=int(duration_s))
    return f"{t0:%H:%M}–{t1:%H:%M} UT"


def fmt_heading(date_iso: str, start_iso: str, duration_s: int) -> str:
    return f"{fmt_date(date_iso)}, {fmt_interval(start_iso, duration_s)}"


FIG4_INTERVAL = fmt_interval(FIG4_START, FIG4_DURATION_S)
FIG4_HEADING = fmt_heading(FIG4_DATE, FIG4_START, FIG4_DURATION_S)
FIG4_EVENT = {
    "obsid": FIG4_OBSID,
    "date": FIG4_DATE,
    "start": FIG4_START,
    "duration_s": FIG4_DURATION_S,
    "interval": FIG4_INTERVAL,
    "heading": FIG4_HEADING,
    "alt": None,
    "ha": None,
    "cal_obsid": "1133139776",
    "cal_name": "CenA",
    "dt_cal": None,
    "cal_within_24h": True,
}

# Extra facts after the common block, same labels and order when present.
EXTRAS = {
    FIG4_OBSID: [
        ("P-angle", "+15.4°"),
        ("Images", "CASA SuperUniform, 570 × 0.5 s"),
        ("Flux", "Haslam 1982 at this pointing"),
    ],
    FIG4_NOON: [
        ("P-angle", "+15.4°"),
        ("Images", "Published SuperUniform FITS, 570 × 0.5 s"),
        ("Flux", "Haslam 1982 at this pointing"),
    ],
    "1133236216": [
        ("P-angle", "+15.0°"),
        (
            "Images",
            "CASA SuperUniform, 582 × 0.5 s, Cen A phase-only bandpass against the "
            "P-AIRCARS sky model (CORRECTED_DATA); Mohan 5σ kept 579 / 579 / 579 / 579; "
            "P-AIRCARS, one 280 s map, four bands (from 03:50:06 UT)",
        ),
        ("Flux", "Haslam 1982 at this pointing"),
    ],
    "1133581016": [
        ("P-angle", "+13.4°"),
        ("Images", "CASA SuperUniform, 583 × 0.5 s; P-AIRCARS, one map over the scan, four bands"),
        ("Flux", "From the calibrator (Cen A, P-AIRCARS with its GGSM sky model)"),
    ],
    "1132976944": [
        ("P-angle", "+16.2°"),
        (
            "Images",
            "CASA SuperUniform, 582 × 0.5 s, Cen A phase-only bandpass against the "
            "P-AIRCARS sky model (CORRECTED_DATA); Mohan 5σ kept 579 / 579 / 579 / 579; "
            "P-AIRCARS, one 280 s map, four bands (from 03:48:54 UT)",
        ),
        ("Flux", "Haslam 1982 at this pointing"),
    ],
    "1111376776": [
        ("P-angle", "−25.7°"),
        ("Images", "CASA SuperUniform, 586 × 0.5 s; Mohan 5σ kept 38 / 583 / 225 / 2; P-AIRCARS, one map over the scan"),
        ("Flux", "From the calibrator (3C444, P-AIRCARS with its GGSM sky model)"),
    ],
    "1089174016": [
        ("P-angle", "+2.3°"),
        ("Images", "CASA SuperUniform, 24 × 10 s, Vir A phase-only bandpass, phase centre at the Sun; Mohan 5σ kept 24 of 24 in every band"),
        ("Flux", "From the calibrator (Vir A, P-AIRCARS with its GGSM sky model)"),
    ],
    "1093148224": [
        ("P-angle", "+19.7°"),
        ("Images", "CASA SuperUniform, 30 × 10 s, DATA column"),
        ("Flux", "Haslam 1982 at this pointing"),
    ],
    "1094959208": [
        ("P-angle", "+24.4°"),
        ("Images", "CASA SuperUniform, 30 × 10 s, DATA column"),
        ("Flux", "Haslam 1982 at this pointing"),
    ],
    "1097380880": [
        ("P-angle", "+26.2°"),
        ("Images", "CASA SuperUniform, 30 × 10 s, DATA column"),
        ("Flux", "Haslam 1982 at this pointing"),
    ],
}

# One primary figure per mapped scan, used in the catalogue and on Images.
# Same date order as the noon list. Figure 4 is the extra 03:39 scan on 3 December.
ATLAS: dict[str, dict[str, str]] = {
    FIG4_OBSID: {
        "thumb": "fig4_vs_paircars.png",
        "alt": "3 December 2015 03:39–03:44 UT, four pipelines",
        "caption": (
            "Published maps, remake, P-AIRCARS self-cal, P-AIRCARS calibrator-only, "
            "AIA 193 Å."
        ),
        "thumb2": "rapthor_1133149192_ch84_A.png",
        "alt2": "3 December 2015 03:39–03:44 UT, rapthor versus P-AIRCARS, 107.5 MHz",
        "caption2": (
            "P-AIRCARS without and with self-cal, rapthor cycles 1 and 3, AIA 193 Å. "
            "107.5 MHz, 3C444 flux scale. Flux within 2 R☉ 27.0–28.3 kJy in all four."
        ),
    },
    "1089174016": {
        "thumb": "jul12_vira_aia.png",
        "alt": "12 July 2014, 108 / 162 / 217 / 240 MHz, Vir A bandpass, AIA 193 Å",
        "caption": (
            "CASA SuperUniform, 24 × 10 s, Vir A bandpass, imaged at the Sun; AIA 193 Å. "
            "Peaks 0.41 / 0.54 / 0.81 / 0.57 MK."
        ),
    },
    "1093148224": {
        "thumb": "aug27_ours_mean.png",
        "alt": "27 August 2014, 108 / 162 / 217 / 240 MHz",
        "caption": (
            "CASA SuperUniform, 30 × 10 s, DATA column. Haslam 1982 at this pointing. "
            "Uncalibrated scale."
        ),
    },
    "1094959208": {
        "thumb": "sep17_ours_mean.png",
        "alt": "17 September 2014, 108 / 162 / 217 / 240 MHz",
        "caption": (
            "CASA SuperUniform, 30 × 10 s, DATA column. Haslam 1982 at this pointing. "
            "108 MHz is a filled disk. Uncalibrated scale."
        ),
    },
    "1097380880": {
        "thumb": "oct15_ours_mean.png",
        "alt": "15 October 2014, 108 / 162 / 217 / 240 MHz",
        "caption": (
            "CASA SuperUniform, 30 × 10 s, DATA column. Haslam 1982 at this pointing. "
            "Uncalibrated scale."
        ),
    },
    "1111376776": {
        "thumb": "march26_casa_vs_paircars.png",
        "alt": "26 March 2015, CASA SuperUniform, P-AIRCARS, AIA 193 Å",
        "caption": (
            "CASA SuperUniform Mohan mean, P-AIRCARS, AIA 193 Å. "
            "Radio colour scale 0–3.90 million K."
        ),
    },
    "1132976944": {
        "thumb": "dec1_casa_vs_paircars.png",
        "alt": "1 December 2015, CASA SuperUniform with Cen A bandpass, P-AIRCARS, AIA 193 Å",
        "caption": (
            "CASA SuperUniform with the Cen A phase-only bandpass against the P-AIRCARS sky "
            "model, Mohan mean (579 of 582 frames kept in every band); P-AIRCARS; AIA 193 Å with "
            "CASA contours. Each panel on its own scale. CASA peaks 1.28 / 1.43 / 1.61 / 0.80 "
            "million K; P-AIRCARS 0.98 / 0.91 / 1.58 / 1.24. Both show disks and the north-west "
            "limb source."
        ),
        "thumb2": "dec1_paircars_aia.png",
        "alt2": "1 December 2015, P-AIRCARS, AIA 193 Å",
        "caption2": (
            "P-AIRCARS, Cen A 1132966928 then self-calibration, one 280 s map per band, "
            "with AIA 193 Å and P-AIRCARS 50 % / 80 % contours. "
            "Peaks 0.98 / 0.91 / 1.58 / 1.24 million K. All four bands are disks; "
            "at 217 and 240 MHz the peak is a compact source on the north-west limb."
        ),
    },
    FIG4_NOON: {
        "thumb": "dec3_noon_rohit_mean.png",
        "alt": "3 December 2015 03:49–03:54 UT, four frequencies",
        "caption": (
            "Published SuperUniform images, mean of 570 × 0.5 s after Mohan 5σ. "
            "Haslam 1982 at this pointing."
        ),
    },
    "1133236216": {
        "thumb": "dec4_casa_vs_paircars.png",
        "alt": "4 December 2015, CASA SuperUniform with Cen A bandpass, P-AIRCARS, AIA 193 Å",
        "caption": (
            "CASA SuperUniform with the Cen A phase-only bandpass against the P-AIRCARS sky "
            "model, Mohan mean (579 of 582 frames kept in every band); P-AIRCARS; AIA 193 Å with "
            "CASA contours. Each panel on its own scale. CASA peaks 1.14 / 1.26 / 1.17 / 0.94 "
            "million K; P-AIRCARS 1.00 / 0.91 / 1.38 / 0.99. The CASA emission still lies "
            "205–280″ south-east of P-AIRCARS; the CASA 240 MHz map is patchy."
        ),
        "thumb2": "dec4_paircars_aia.png",
        "alt2": "4 December 2015, P-AIRCARS, AIA 193 Å",
        "caption2": (
            "P-AIRCARS, Cen A 1133236576 then self-calibration, one 280 s map per band, "
            "with AIA 193 Å and P-AIRCARS 50 % / 80 % contours. "
            "Peaks 1.00 / 0.91 / 1.38 / 0.99 million K. All four bands are disks."
        ),
    },
    "1133581016": {
        "thumb": "dec8_casa_vs_paircars.png",
        "alt": "8 December 2015, CASA SuperUniform, P-AIRCARS, AIA 193 Å",
        "caption": (
            "CASA SuperUniform, mean of 583 × 0.5 s, P-AIRCARS, AIA 193 Å. "
            "Radio colour scale 0–1.10 million K."
        ),
    },
}


def head(title: str, *, root: str = ".") -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="{FONT}" rel="stylesheet">
<link rel="stylesheet" href="{root}/css/site.css">
</head>
<body>
"""


def nav(*, root: str = ".", current: str = "") -> str:
    def item(href: str, label: str, key: str) -> str:
        if current == key:
            return f"<strong>{label}</strong>"
        return f'<a href="{root}/{href}">{label}</a>'

    return f"""<nav class="top wrap-wide">
  <div>{item("index.html", "Quiet Sun", "index")} · MWA 2013–2015, 2024–2026</div>
  <div>
    {item("images.html", "Images", "images")}
    &ensp;{item("runs.html", "Runs", "runs")}
    &ensp;{item("data.html", "Data", "data")}
    &ensp;{item("deepdives.html", "Deep dives", "deepdives")}
  </div>
</nav>
"""


def foot() -> str:
    return """<footer class="wrap-wide">
  Brightness temperature in million K. Sharma &amp; Oberoi 2020.
  <a href="https://github.com/i4Ds/mwa-quiet-sun">Quiet Sun</a> ·
  <a href="https://github.com/i4Ds/mwa-flares">Flares</a>
</footer>
</body>
</html>
"""


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


MEDIA_FILES = {
    "fig4_vs_paircars.png": "quiet2015/fig4_vs_paircars.png",
    "rapthor_1133149192_ch84_A.png": "quiet2015/rapthor_1133149192_ch84_A.png",
    "fig4_162_vs_paircars.png": "quiet2015/fig4_162_vs_paircars.png",
    "fig4_his_mean.png": "sharma2020/fig4_his_mean.png",
    "fig4_ours_mean.png": "sharma2020/fig4_ours_mean.png",
    "fig4_his_vs_ours.png": "sharma2020/fig4_his_vs_ours.png",
    "fig4_diff.png": "sharma2020/fig4_diff.png",
    "fig4_paper.png": "sharma2020/fig4_paper.png",
    "fig4_ours_strip_108.png": "sharma2020/fig4_ours_strip_108.png",
    "fig4_ours_strip_162.png": "sharma2020/fig4_ours_strip_162.png",
    "fig4_ours_strip_217.png": "sharma2020/fig4_ours_strip_217.png",
    "fig4_ours_strip_240.png": "sharma2020/fig4_ours_strip_240.png",
    "haslam_sky.png": "sharma2020/haslam_sky.png",
    "compare_flux.png": "sharma2020/compare_flux.png",
    "fig4_raw_scanmean.png": "sharma2020/fig4_raw_scanmean.png",
    "fig4_snap_rohit_vs_casa.png": "sharma2020/fig4_snap_rohit_vs_casa.png",
    "uv_amp.png": "sharma2020/uv_amp.png",
    "snap_data_vs_corrected.png": "sharma2020/snap_data_vs_corrected.png",
    "dec4_paircars_aia.png": "quiet2015/dec4_paircars_aia.png",
    "dec4_cena_selfcheck.png": "quiet2015/dec4_cena_selfcheck.png",
    "dec4_paircars_ds.png": "quiet2015/dec4_paircars_ds.png",
    "dec4_paircars_cal_amp.png": "quiet2015/dec4_paircars_cal_amp.png",
    "dec4_paircars_cal_phase.png": "quiet2015/dec4_paircars_cal_phase.png",
    "dec4_paircars_gcal_amp.png": "quiet2015/dec4_paircars_gcal_amp.png",
    "dec4_paircars_gcal_phase.png": "quiet2015/dec4_paircars_gcal_phase.png",
    "dec3_cena_phased.png": "quiet2015/dec3_cena_phased.png",
    "dec3_noon_rohit_mean.png": "quiet2015/dec3_noon_rohit_mean.png",
    "dec8_ours_mean.png": "quiet2015/dec8_ours_mean.png",
    "dec8_casa_vs_paircars.png": "quiet2015/dec8_casa_vs_paircars.png",
    "dec4_casa_vs_paircars.png": "quiet2015/dec4_casa_vs_paircars.png",
    "dec4_iquv_108.8.gif": "quiet2015/dec4_iquv/dec4_iquv_108.8.gif",
    "dec4_iquv_161.28.gif": "quiet2015/dec4_iquv/dec4_iquv_161.28.gif",
    "dec4_iquv_217.59.gif": "quiet2015/dec4_iquv/dec4_iquv_217.59.gif",
    "dec4_iquv_240.63.gif": "quiet2015/dec4_iquv/dec4_iquv_240.63.gif",
    "dec4_I24.gif": "quiet2015/dec4_stokesI/dec4_I24.gif",
    "dec4_I24_kf.gif": "quiet2015/dec4_stokesI/dec4_I24_kf.gif",
    "dec4_I_79.36.gif": "quiet2015/dec4_stokesI/dec4_I_79.36.gif",
    "dec4_I_80.64.gif": "quiet2015/dec4_stokesI/dec4_I_80.64.gif",
    "dec4_I_88.31.gif": "quiet2015/dec4_stokesI/dec4_I_88.31.gif",
    "dec4_I_89.59.gif": "quiet2015/dec4_stokesI/dec4_I_89.59.gif",
    "dec4_I_97.28.gif": "quiet2015/dec4_stokesI/dec4_I_97.28.gif",
    "dec4_I_98.56.gif": "quiet2015/dec4_stokesI/dec4_I_98.56.gif",
    "dec4_I_107.52.gif": "quiet2015/dec4_stokesI/dec4_I_107.52.gif",
    "dec4_I_108.8.gif": "quiet2015/dec4_stokesI/dec4_I_108.8.gif",
    "dec4_I_119.03.gif": "quiet2015/dec4_stokesI/dec4_I_119.03.gif",
    "dec4_I_120.31.gif": "quiet2015/dec4_stokesI/dec4_I_120.31.gif",
    "dec4_I_131.84.gif": "quiet2015/dec4_stokesI/dec4_I_131.84.gif",
    "dec4_I_133.12.gif": "quiet2015/dec4_stokesI/dec4_I_133.12.gif",
    "dec4_I_144.63.gif": "quiet2015/dec4_stokesI/dec4_I_144.63.gif",
    "dec4_I_145.91.gif": "quiet2015/dec4_stokesI/dec4_I_145.91.gif",
    "dec4_I_160.0.gif": "quiet2015/dec4_stokesI/dec4_I_160.0.gif",
    "dec4_I_161.28.gif": "quiet2015/dec4_stokesI/dec4_I_161.28.gif",
    "dec4_I_177.91.gif": "quiet2015/dec4_stokesI/dec4_I_177.91.gif",
    "dec4_I_179.19.gif": "quiet2015/dec4_stokesI/dec4_I_179.19.gif",
    "dec4_I_195.84.gif": "quiet2015/dec4_stokesI/dec4_I_195.84.gif",
    "dec4_I_197.12.gif": "quiet2015/dec4_stokesI/dec4_I_197.12.gif",
    "dec4_I_216.31.gif": "quiet2015/dec4_stokesI/dec4_I_216.31.gif",
    "dec4_I_217.59.gif": "quiet2015/dec4_stokesI/dec4_I_217.59.gif",
    "dec4_I_239.35.gif": "quiet2015/dec4_stokesI/dec4_I_239.35.gif",
    "dec4_I_240.63.gif": "quiet2015/dec4_stokesI/dec4_I_240.63.gif",
    "dec4_aia24_I.png": "quiet2015/dec4_aia24/dec4_aia24_I.png",
    "dec4_aia24_Q.png": "quiet2015/dec4_aia24/dec4_aia24_Q.png",
    "dec4_aia24_U.png": "quiet2015/dec4_aia24/dec4_aia24_U.png",
    "dec4_aia24_V.png": "quiet2015/dec4_aia24/dec4_aia24_V.png",
    "dec4_aia24_spectrum.png": "quiet2015/dec4_aia24/dec4_aia24_spectrum.png",
    "dec4_aia24_nopol_I.png": "quiet2015/dec4_aia24/dec4_aia24_nopol_I.png",
    "dec4_aia24_nopol_spectrum.png": "quiet2015/dec4_aia24/dec4_aia24_nopol_spectrum.png",
    "dec1_casa_vs_paircars.png": "quiet2015/dec1_casa_vs_paircars.png",
    "dec1_cena_selfcheck.png": "quiet2015/dec1_cena_selfcheck.png",
    "dec1_paircars_aia.png": "quiet2015/dec1_paircars_aia.png",
    "march26_mean.png": "quiet2015/march26_mean.png",
    "march26_casa_vs_paircars.png": "quiet2015/march26_casa_vs_paircars.png",
    "dec3noon_casa_vs_paircars.png": "quiet2015/dec3noon_casa_vs_paircars.png",
    "jul12_ours_mean.png": "quiet2015/jul12_ours_mean.png",
    "jul12_vira_aia.png": "quiet2015/jul12_vira_aia.png",
    "jul12_calibrated.png": "quiet2015/jul12_calibrated.png",
    "jul12_cal_selfcheck.png": "quiet2015/jul12_cal_selfcheck.png",
    "aug27_ours_mean.png": "quiet2015/aug27_ours_mean.png",
    "sep17_ours_mean.png": "quiet2015/sep17_ours_mean.png",
    "oct15_ours_mean.png": "quiet2015/oct15_ours_mean.png",
}


def load_pointing() -> dict[str, dict]:
    if not POINTING_JSON.is_file():
        return {}
    return json.loads(POINTING_JSON.read_text())


def apply_pointing(d: dict, recs: dict[str, dict]) -> None:
    rec = recs.get(d["obsid"])
    if not rec:
        return
    d["az"] = rec.get("az_deg")
    d["za"] = rec.get("za_deg")
    d["pointing_mid"] = rec.get("mid")
    if d.get("alt") is None and rec.get("alt_deg") is not None:
        d["alt"] = rec["alt_deg"]


# The published gallery checkout. A figure whose source is not in this checkout (GIFs and
# PNGs are not all in git) is taken from the copy already published there, so a build from
# another checkout never drops it (28 Dec 2026: a build lost the 4 Dec movie and the pointing figures).
GALLERY = Path(os.environ.get("QS_GALLERY", Path.home() / "Projects" / "mwa-quiet-sun"))


def gallery_times() -> dict[str, float]:
    """Last commit time of every file under the gallery's media/ (one git call). A file taken
    from there gets this time, so its caption says when it was published, not checked out."""
    import subprocess
    try:
        log = subprocess.run(["git", "-C", str(GALLERY), "log", "--format=@%ct", "--name-only", "--", "media"],
                             capture_output=True, text=True, timeout=120).stdout
    except Exception:  # noqa: BLE001
        return {}
    out: dict[str, float] = {}
    t = 0.0
    for line in log.splitlines():
        if line.startswith("@"):
            t = float(line[1:])
        elif line and line not in out:
            out[line] = t
    return out


def _from_gallery(src: Path, dest: Path, times: dict[str, float]) -> None:
    shutil.copy2(src, dest)
    t = times.get(str(src.relative_to(GALLERY)))
    if t:
        os.utime(dest, (t, t))


def copy_media() -> dict[str, str]:
    MEDIA.mkdir(parents=True, exist_ok=True)
    out = {}
    missing = []
    times = gallery_times()
    for name, rel in MEDIA_FILES.items():
        src = FIG / rel
        if not src.is_file() and (GALLERY / "media" / name).is_file():
            _from_gallery(GALLERY / "media" / name, MEDIA / name, times)
            out[name] = f"media/{name}"
        elif src.is_file():
            shutil.copy2(src, MEDIA / name)
            out[name] = f"media/{name}"
        else:
            missing.append(name)
    if missing:
        print(f"media not found here nor in {GALLERY}: {', '.join(missing)}")
    out.update(qs_page.copy_media(MEDIA, keep=generated))
    dest = MEDIA / "pointing"
    dest.mkdir(parents=True, exist_ok=True)
    pdir = POINTING_DIR if len(list(POINTING_DIR.glob("*.png"))) > 1 else GALLERY / "media" / "pointing"
    if pdir.is_dir():
        for png in sorted(pdir.glob("*.png")):
            if pdir == POINTING_DIR:
                shutil.copy2(png, dest / png.name)
            else:
                _from_gallery(png, dest / png.name, times)
            key = f"pointing/{png.name}"
            out[key] = f"media/{key}"
    return out


def figure(media: dict[str, str], name: str, alt: str, caption: str, *, prefix: str = "") -> str:
    src = media.get(name)
    if not src:
        return ""
    f = SITE / src     # copy2 keeps the source's time: when the figure was made
    if f.exists() and "Made 20" not in caption:
        caption = (f'{caption} <span class="made">Made '
                   f'{datetime.fromtimestamp(f.stat().st_mtime):%Y-%m-%d %H:%M}.</span>')
    return (
        f'<div class="figure"><img src="{prefix}{src}" alt="{e(alt)}"></div>\n'
        f'<p class="caption">{caption}</p>\n'
    )


def dated_section(title: str, added: str, updated: str | None = None) -> str:
    """Section heading with the time it went on the gallery (and last changed), gallery-repo
    commit times in the laptop's local time, UTC+5:30. Add the stamp by hand for new sections."""
    def f(t: str) -> str:
        d = datetime.strptime(t, "%Y-%m-%d %H:%M")
        return f"{d.day} {d:%b %Y}, {d:%H:%M}"
    stamp = f"Added {f(added)}"
    if updated and updated != added:
        stamp += f" · updated {f(updated)}"
    return (f'<h2 class="section">{e(title)}</h2>\n'
            f'<p class="stamp">{stamp} (UTC+5:30)</p>\n')


def pointing_figure(media: dict[str, str], d: dict, *, prefix: str = "") -> str:
    mid = d.get("pointing_mid")
    if mid:
        t = datetime.strptime(mid, "%Y-%m-%dT%H:%M:%S")
        when = f"{t:%-d %B %Y} {t:%H:%M} UT"
    else:
        when = d.get("heading") or "this pointing"
    return figure(
        media,
        f"pointing/{d['obsid']}.png",
        "Haslam 1982 at this pointing",
        (
            f"Sky at 408 MHz (Haslam et al. 1982) around the pointing, for context only (not used for the flux scale), {when}. "
            "Tile beam 90 / 9 / 0.9 % on the right. Sun in yellow."
        ),
        prefix=prefix,
    )


def calibrator_text(d: dict) -> str:
    if d.get("cal_obsid") and d.get("dt_cal") is not None:
        window = "within 24 h" if d.get("cal_within_24h") else "outside 24 h"
        return (
            f'{e(d["cal_name"])} · {e(d["cal_obsid"])} · '
            f'{d["dt_cal"]:+.2f} h ({window})'
        )
    if d.get("cal_obsid"):
        name = e(d["cal_name"]) + " · " if d.get("cal_name") else ""
        return f'{name}{e(d["cal_obsid"])}'
    return "none listed"


def facts(d: dict, extra: list[tuple[str, str]] | None = None) -> str:
    items: list[tuple[str, str]] = [
        ("Time", d["interval"]),
        ("Observation", d["obsid"]),
        (
            "Elevation",
            f'{d["alt"]:.1f}°' if d.get("alt") is not None else "—",
        ),
        (
            "Hour angle",
            f'{d["ha"]:+.2f} h' if d.get("ha") is not None else "—",
        ),
        (
            "Azimuth",
            f'{d["az"]:.1f}°' if d.get("az") is not None else "—",
        ),
        (
            "Zenith",
            f'{d["za"]:.1f}°' if d.get("za") is not None else "—",
        ),
        ("Calibrator", calibrator_text(d)),
    ]
    if extra:
        items.extend(extra)
    rows = "".join(
        f"<div><dt>{e(k)}</dt><dd>{v if k == 'Calibrator' else e(v)}</dd></div>"
        for k, v in items
    )
    return f'<dl class="facts">{rows}</dl>\n'


def index_highlight(media: dict[str, str]) -> str:
    """One quiet-Sun result above the catalogue. Not a second image list.
    3 Dec 2026: 8 December highlight removed. 6 Dec 2026: André wants no highlight on the gallery
    (highlights go on the umbrella repo README)."""
    return ""
    img = figure(
        media,
        "dec4_I24.gif",
        "4 December 2015, P-AIRCARS Stokes I, all 24 coarse channels side by side, 28 frames of 10 s",
        (
            "P-AIRCARS Stokes I, one 1.28 MHz coarse channel per panel, 79–241 MHz, 28 frames of "
            "10 s from 03:50:06.5 to 03:54:46.5 UT. Rayleigh–Jeans brightness temperature, "
            "0–1.4 million K; contours at 50 % and 80 % of each frame's peak; circle at 1 solar "
            "radius. Peaks 0.9–1.1 MK in most channels, 1.3–1.4 MK at 196–218 MHz."
        ),
    )
    if not img:
        return ""
    return (
        '<div class="highlight">\n'
        '<p class="kicker">Quiet Sun, 24 frequencies, 10 s</p>\n'
        '<h2 class="section">4 December 2015, 03:50–03:55 UT</h2>\n'
        '<p class="stamp">Added 6 Dec 2026, 12:02 (UTC+5:30)</p>\n'
        '<p class="lede">'
        "The quiet Sun at all 24 MWA coarse channels, 79 to 241 MHz, every 10 s over the "
        "whole 280 s scan, calibrated on Cen A and self-calibrated with P-AIRCARS. "
        "The disk shows in every channel and frame; only the first two frames at 131.84 MHz are noisy."
        "</p>\n"
        f"{img}"
        '<p class="note"><a href="o/1133236216.html">'
        "4 December 2015: single-channel movies, full Stokes, AIA 193 Å comparison</a></p>\n"
        "</div>\n"
    )


def index_page(days: list[dict], media: dict[str, str]) -> str:
    n = len(days)
    n_cal = sum(1 for d in days if d["cal_within_24h"])
    n_map = sum(1 for d in days if d["status"] == "mapped")
    n_wait = sum(1 for d in days if d["status"] == "waiting")
    n_quiet = sum(1 for d in days if d["quiet"])
    years = sorted({d["year"] for d in days})

    chips = ['<button type="button" class="chip" data-year="all" aria-pressed="true">All years</button>']
    for y in years:
        chips.append(
            f'<button type="button" class="chip" data-year="{y}" aria-pressed="false">{y}</button>'
        )
    chips.append(
        '<button type="button" class="chip" data-filter="cal" aria-pressed="false">Calibrator within 24 h</button>'
    )
    chips.append(
        '<button type="button" class="chip" data-filter="quiet" aria-pressed="false">GOES and radio quiet</button>'
    )
    chips.append(
        '<button type="button" class="chip" data-filter="work" aria-pressed="false">Imaged or in progress</button>'
    )

    blocks = []
    for y in years:
        ydays = [d for d in days if d["year"] == y]
        rows = []
        for d in ydays:
            alt_w = max(4, min(100, round(100 * d["alt"] / 90)))
            cal = d["cal_name"] if d["cal_name"] else "—"
            dt = f'{d["dt_cal"]:+.1f} h' if d["dt_cal"] is not None else "—"
            st = {
                "mapped": ("mapped", "Mapped"),
                "waiting": ("waiting", "In progress"),
                "none": ("none", "Not yet"),
            }[d["status"]]
            href = f'o/{d["obsid"]}.html'
            search = (
                d["date"] + " " + d["heading"] + " " + d["obsid"] + " "
                + (d["cal_name"] or "")
            )
            if d["obsid"] == FIG4_NOON:
                search += " " + FIG4_OBSID + " " + FIG4_HEADING
            atlas = {} if generated(d["obsid"]) else ATLAS.get(d["obsid"], {})
            thumb_src = media.get(atlas["thumb"]) if atlas else media.get(f'qs/{d["obsid"]}/25_pc_aia24_maps.png')
            if thumb_src and thumb_src.endswith(".svg"):
                thumb_src = thumb_src[:-4] + ".png"     # small raster thumbnail in the list
            if d["status"] == "mapped" and thumb_src:
                maps_cell = (
                    f'<td class="status mapped">'
                    f'<a class="map-thumb" href="{href}">'
                    f'<img src="{thumb_src}" alt="">'
                    f"<span>Mapped</span></a></td>"
                )
            else:
                maps_cell = f'<td class="status {st[0]}">{st[1]}</td>'
            rows.append(
                f'<tr data-year="{d["year"]}" data-cal="{1 if d["cal_within_24h"] else 0}" '
                f'data-work="{1 if d["status"] != "none" else 0}" '
                f'data-quiet="{1 if d["quiet"] else 0}" '
                f'data-text="{e(search.lower())}">'
                f'<td><a class="date" href="{href}">{e(fmt_date_short(d["date"]))}</a></td>'
                f'<td>{e(d["interval"])}</td>'
                f'<td class="hide-sm mono">{e(d["obsid"])}</td>'
                f'<td><span class="altbar" title="{d["alt"]:.1f}°">'
                f'<i style="width:{alt_w}%"></i></span>{d["alt"]:.0f}°</td>'
                f'<td>{e(cal)}</td>'
                f'<td class="hide-sm">{e(dt)}</td>'
                f"{maps_cell}"
                f"</tr>"
            )
        blocks.append(
            f'<h2 class="year-head" data-year="{y}">{y}'
            f'<span class="year-n"> · {len(ydays)} days</span></h2>\n'
            f'<table class="days" data-year="{y}">'
            f"<thead><tr><th>Date</th><th>Time</th>"
            f"<th class='hide-sm'>Observation</th>"
            f"<th>Elevation</th><th>Calibrator</th>"
            f"<th class='hide-sm'>From cal</th><th>Maps</th></tr></thead>"
            f"<tbody>{''.join(rows)}</tbody></table>"
        )

    return (
        head("Quiet Sun, 2013–2026")
        + nav(current="index")
        + f"""<main class="wrap-wide">
  <p class="kicker">Murchison Widefield Array</p>
  <h1>Quiet Sun at local noon</h1>
  <p class="lede">
    One Sun scan per day, the one nearest local noon: 2013–2015 (MWA Phase I) and
    2024–2026 (Phase III). Phase II (2016–2023) is not included.
    Quiet means no GOES flare of class C or above within an hour of the scan and no
    radio burst during the scan (Learmonth, e-Callisto).
  </p>
  <div class="stats">
    <div><b>{n}</b><span>noon days</span></div>
    <div><b>{n_quiet}</b><span>GOES and radio quiet</span></div>
    <div><b>{n_cal}</b><span>calibrator within 24 h</span></div>
    <div><b>{n_map}</b><span>with maps</span></div>
    <div><b>{n_wait}</b><span>imaging in progress</span></div>
  </div>
  {index_highlight(media)}
  <div class="toolbar">
    <input type="search" id="q" placeholder="Search date, time, calibrator" autocomplete="off">
    {"".join(chips)}
  </div>
  {"".join(blocks)}
</main>
"""
        + foot().replace("</body>", '<script src="js/catalogue.js"></script>\n</body>')
    )


def neighbours(days: list[dict], idx: int) -> tuple[dict | None, dict | None]:
    prev = days[idx - 1] if idx > 0 else None
    nxt = days[idx + 1] if idx + 1 < len(days) else None
    return prev, nxt


def pager_html(prev: dict | None, nxt: dict | None) -> str:
    left = (
        f'<a href="{prev["obsid"]}.html">← {e(prev["heading"])}</a>'
        if prev
        else "<span></span>"
    )
    right = (
        f'<a href="{nxt["obsid"]}.html">{e(nxt["heading"])} →</a>'
        if nxt
        else "<span></span>"
    )
    return f'<div class="pager">{left}{right}</div>'


def day_intro() -> str:
    return '<p class="kicker">Quiet Sun</p>\n'


def day_body(d: dict, media: dict[str, str]) -> str:
    if d["obsid"] == FIG4_NOON:
        return (
            f"""
{day_intro()}<h1>{e(fmt_date(d["date"]))}</h1>
<p class="lede">The 03:39 scan is Sharma &amp; Oberoi 2020 Figure 4: published maps, our remake, and P-AIRCARS. The 03:49 scan is the noon pick: published SuperUniform FITS, and P-AIRCARS when that cube exists.</p>
<h2 class="section">{e(FIG4_INTERVAL)}</h2>
{facts(FIG4_EVENT, EXTRAS[FIG4_OBSID])}
"""
            + figure(
                media, "fig4_vs_paircars.png",
                "Published maps, remake, P-AIRCARS self-cal, P-AIRCARS calibrator-only, AIA 193 Å ",
                "AIA 193 Å (Fe XII) is the EUV reference. "
                "Peaks at 108 MHz: 0.89 / 0.89 / 0.82 / 0.83 million K. "
                "At 162 MHz: 0.99 / 1.01 / 0.88 / 0.90. At 217 and 240 MHz P-AIRCARS is noise.",
                prefix="../",
            )
            + figure(
                media, "fig4_ours_mean.png",
                "Our remake, mean of 570 frames ",
                "Our remake, mean of 570 SuperUniform frames. Peaks 0.89 / 1.01 / 1.10 / 0.63 million K. "
                "Each panel scaled to its own peak.",
                prefix="../",
            )
            + pointing_figure(media, FIG4_EVENT, prefix="../")
            + f'<p class="note"><a href="{FIG4_OBSID}.html">{e(FIG4_HEADING)}</a></p>\n'
            + f"""
<h2 class="section" id="noon">{e(d["interval"])}</h2>
{facts(d, EXTRAS[FIG4_NOON])}
"""
            + figure(
                media, "dec3_noon_rohit_mean.png",
                f"{d['heading']}, 108 / 162 / 217 / 240 MHz ",
                "Published SuperUniform images, mean of 570 × 0.5 s after Mohan 5σ. "
                "Haslam 1982 at this pointing, not Oberoi 2017 Table 1. "
                "Each panel scaled to its own peak. "
                "Peaks 1.15 / 1.43 / 1.39 / 0.78 MK. "
                "Whole-Sun flux 3.52 / 8.15 / 14.61 / 9.67 solar flux units. "
                "Mohan F(ν) = 41 / 302 / 49 / 103. The 162 MHz conversion is large; "
                "the mean is still a disk.",
                prefix="../",
            )
            + figure(
                media, "dec3noon_casa_vs_paircars.png",
                f"{d['heading']}, published SuperUniform and P-AIRCARS, 108 / 162 / 217 / 240 MHz ",
                "4 × 2. Published SuperUniform, mean of 570 × 0.5 s, against P-AIRCARS, "
                "one map over the scan. White contours are the published 50 % and 80 %.",
                prefix="../",
            )
            + '<h2 class="section">Calibrator</h2>\n'
            + (
                '<p class="note">Catalogue calibrator: Cen A 1133139776, 01:02 UT, 2.8 h before noon. '
                "Metafits delay centre 13h35m31s −40d20m, about 3.3° from NGC 5128. "
                "P-AIRCARS for this day used 3C444 1133161488, not this scan.</p>\n"
            )
            + figure(
                media, "dec3_cena_phased.png",
                "Cen A 1133139776, 2015-12-03 01:02 UT, Briggs 0, phase centre NGC 5128 ",
                "Uncalibrated DATA, 40″ cells. White cross: NGC 5128. "
                "108 MHz shows extended emission west of the nucleus; 162–240 MHz are sidelobe-dominated. "
                "Same delay-centre offset as on 4 December.",
                prefix="../",
            )
            + pointing_figure(media, d, prefix="../")
        )
    extras = qs_page.facts_extra(d["obsid"]) if generated(d["obsid"]) else EXTRAS.get(d["obsid"])
    head_block = f"""
{day_intro()}<h1>{e(d["heading"])}</h1>
{facts(d, extras)}
"""
    # Pages from the quiet-Sun controller (one template for every observation).
    # The hand-written blocks below are retired once the gate days are regenerated.
    page = qs_page.body(d, head_block, media, pointing_figure(media, d, prefix="../")) if generated(d["obsid"]) else None
    if page:
        return page
    if d["obsid"] == "1133236216":
        pfx = "../"
        # Result sections newest first; Calibrator and P-AIRCARS steps stay at the end as reference.
        return (
            head_block
            + dated_section("P-AIRCARS Stokes I movie, 24 coarse channels, Cen A flags kept", "2026-12-20 12:03")
            + (
                '<p class="note">All 24 coarse channels, Stokes I, 28 frames of 10 s from 03:50:06.5 to 03:54:46.5 UT, Briggs 0, primary-beam corrected, with the polarisation self-calibration. Rerun on 17–20 December 2026 with P-AIRCARS on calculon changed to keep the Cen A flags through the Cen A bandpass flagging step (<a href="https://github.com/i4Ds/solar-burst-multiview/blob/main/docs/paircars-walkthrough-dec4.md">walkthrough</a> B3.4). Pair 76-77 (97.28 / 98.56 MHz) uses the Cen A scan with its four FM-interference channels (97.995, 98.155, 98.795, 98.955 MHz) flagged by hand, and the flag reset at the start of P-AIRCARS switched off so that those flags stay. Rayleigh–Jeans brightness temperature with each frame\'s beam, 0–1.4 MK, contours at 50 % and 80 % of each frame\'s peak, circle at 1 solar radius.</p>\n'
                '<ul class="note">'
                '<li>98.56 MHz now matches 97.28 MHz: median peak over the 28 frames 1.09 and 1.08 MK, against 1.46 and 1.05 MK in the movie further down, where the Cen A flags were cleared. The ×1.56 at 98.56 MHz in the next section therefore came from the cleared Cen A flags, not from the polarisation self-calibration alone (walkthrough B9).</li>'
                '<li>Median peak 0.94–1.09 MK from 79 to 180 MHz, 1.34–1.42 MK from 196 to 218 MHz, 1.10–1.12 MK at 239–241 MHz.</li>'
                '<li>From one 10 s frame to the next the peak changes by a median of 0.1–0.7 % per channel and by at most 2.2 %, except at 131.84 MHz, whose first frames are noisier (up to 15 %).</li>'
                '</ul>\n'
            )
            + figure(
                media, "dec4_I24_kf.gif",
                f"{d['heading']}, P-AIRCARS Stokes I, all 24 coarse channels side by side, 28 frames of 10 s, Cen A flags kept",
                "All 24 coarse channels side by side, frame by frame (±2000″, circle at 1 solar radius), Cen A flags kept.",
                prefix=pfx,
            )
            + dated_section("P-AIRCARS without polarisation self-calibration, 24 coarse channels", "2026-12-12 08:15")
            + (
                '<p class="note">The same 10 s at the AIA time (03:52:26.5–03:52:36.5 UT) for all 24 coarse channels, rerun on 11–12 December 2026 with the Cen A calibration and the intensity self-calibration only, without the polarisation self-calibration. Stokes I, Briggs 0, primary-beam corrected. Pair 76-77 (97.28 / 98.56 MHz) uses the Cen A scan with its four FM-interference channels flagged. These are the values to use for this morning; the movies and the full-Stokes sections below still include the polarisation self-calibration.</p>\n'
                '<ul class="note">'
                '<li>Stokes I peak brightness temperature is 0.86–1.01 MK from 79 to 180 MHz and 0.98–1.04 MK at 239–241 MHz. 195.84–217.59 MHz stays bright, 1.34–1.39 MK, as with the polarisation self-calibration: the bright regions in the south-west and east are real at these frequencies.</li>'
                '<li>98.56 MHz is no longer an outlier: 0.93 MK and 26.6 kJy within 2 R☉, against 0.98 MK and 26.4 kJy at 97.28 MHz.</li>'
                '<li>The polarisation self-calibration had raised the flux within 2 R☉ by ×1.56 at 98.56 MHz, ×1.12 and ×1.07 at 160.00 and 161.28 MHz, ×1.02–1.10 at the other channels below 125 MHz, and changed it by less than 7 % (either way) at the other channels from 131 to 241 MHz.</li>'
                '<li>Cause, found on 11 December 2026 on pair 76-77 with all intermediate steps kept: the polarisation self-calibration solves a full 2×2 complex Jones matrix per tile with QuartiCal, then normalises the solutions so that their least-squares average is the identity (P-AIRCARS calibration.py, quartical_matrix_normalize; Kansabanik et al. 2022 eq. 21). That does not keep the median gain at 1: after normalisation the median |g| was 0.955 at 97.28 MHz and 0.885 (XX) at 98.56 MHz, so applying the gains raised the visibilities by ×1.09 and ×1.22 (XX). The later rounds keep that level because each round predicts its model from the brightened image. Why the 98.56 MHz gains scatter more is not confirmed.</li>'
                '</ul>\n'
            )
            + figure(
                media, "dec4_aia24_nopol_I.png",
                f"{d['heading']}, 24 coarse channels, P-AIRCARS Stokes I without polarisation self-calibration, 10 s at 03:52:26.5 UT, with AIA 193 Å",
                "Stokes I without the polarisation self-calibration, one 10 s image per coarse channel. Rayleigh–Jeans brightness temperature with each channel's beam, 0–1.4 MK; contours at 50 % and 80 % of each channel's peak; circles at 1 and 2 solar radii. First panel: AIA 193 Å at 03:52:30 UT with every channel's 50 % contour, coloured by frequency.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_aia24_nopol_spectrum.png",
                f"{d['heading']}, 24 coarse channels, peak brightness temperature and flux with and without polarisation self-calibration",
                "Left: Stokes I peak brightness temperature with (grey) and without (orange) the polarisation self-calibration. Right: flux within 2 R☉, with over without.",
                prefix=pfx,
            )
            + dated_section("P-AIRCARS Stokes I movies, 10 s", "2026-12-04 22:02", "2026-12-12 08:15")
            + (
                '<p class="note">All 24 coarse channels, Stokes I, 28 frames of 10 s from 03:50:06.5 to 03:54:46.5 UT, Briggs 0, primary-beam corrected, calibration as in the sections below (Cen A with polarisation calibration, then self-calibration on the Sun, including the polarisation self-calibration; see the section above: these movies are 2–10 % too bright below 125 MHz, 7–12 % at 160–161 MHz, and ×1.56 at 98.56 MHz; these movies cleared the Cen A flags, see the first section for the run that keeps them). Eight channels (107.52, 108.80, 160.00, 161.28, 216.31, 217.59, 239.35, 240.63 MHz) are Stokes I from the full-Stokes run below; the other 16 come from a Stokes I run finished on 5 December 2026, 01:57 (UTC+5:30). Rayleigh–Jeans brightness temperature with each frame\'s beam, 0–1.4 MK, contours at 50 % and 80 % of each frame\'s peak, circles at 1 and 2 solar radii. 131.84 MHz: the first two frames (03:50:06.5 and 03:50:16.5 UT) are much noisier, about one sixth of that channel\'s usual peak over off-disk noise; every other frame in all 24 channels is within the normal scatter.</p>\n'
            )
            + figure(
                media, "dec4_I24.gif",
                f"{d['heading']}, P-AIRCARS Stokes I, all 24 coarse channels side by side, 28 frames of 10 s",
                "All 24 coarse channels side by side, frame by frame (±2000″, circle at 1 solar radius).",
                prefix=pfx,
            )
            + figure(
                media, "dec4_I_79.36.gif",
                f"{d['heading']}, P-AIRCARS Stokes I at 79.36 MHz, 28 frames of 10 s",
                "79.36 MHz.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_I_80.64.gif",
                f"{d['heading']}, P-AIRCARS Stokes I at 80.64 MHz, 28 frames of 10 s",
                "80.64 MHz.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_I_88.31.gif",
                f"{d['heading']}, P-AIRCARS Stokes I at 88.31 MHz, 28 frames of 10 s",
                "88.31 MHz.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_I_89.59.gif",
                f"{d['heading']}, P-AIRCARS Stokes I at 89.59 MHz, 28 frames of 10 s",
                "89.59 MHz.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_I_97.28.gif",
                f"{d['heading']}, P-AIRCARS Stokes I at 97.28 MHz, 28 frames of 10 s",
                "97.28 MHz.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_I_98.56.gif",
                f"{d['heading']}, P-AIRCARS Stokes I at 98.56 MHz, 28 frames of 10 s",
                "98.56 MHz.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_I_107.52.gif",
                f"{d['heading']}, P-AIRCARS Stokes I at 107.52 MHz, 28 frames of 10 s",
                "107.52 MHz.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_I_108.8.gif",
                f"{d['heading']}, P-AIRCARS Stokes I at 108.80 MHz, 28 frames of 10 s",
                "108.80 MHz.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_I_119.03.gif",
                f"{d['heading']}, P-AIRCARS Stokes I at 119.03 MHz, 28 frames of 10 s",
                "119.03 MHz.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_I_120.31.gif",
                f"{d['heading']}, P-AIRCARS Stokes I at 120.31 MHz, 28 frames of 10 s",
                "120.31 MHz.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_I_131.84.gif",
                f"{d['heading']}, P-AIRCARS Stokes I at 131.84 MHz, 28 frames of 10 s",
                "131.84 MHz.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_I_133.12.gif",
                f"{d['heading']}, P-AIRCARS Stokes I at 133.12 MHz, 28 frames of 10 s",
                "133.12 MHz.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_I_144.63.gif",
                f"{d['heading']}, P-AIRCARS Stokes I at 144.63 MHz, 28 frames of 10 s",
                "144.63 MHz.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_I_145.91.gif",
                f"{d['heading']}, P-AIRCARS Stokes I at 145.91 MHz, 28 frames of 10 s",
                "145.91 MHz.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_I_160.0.gif",
                f"{d['heading']}, P-AIRCARS Stokes I at 160.00 MHz, 28 frames of 10 s",
                "160.00 MHz.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_I_161.28.gif",
                f"{d['heading']}, P-AIRCARS Stokes I at 161.28 MHz, 28 frames of 10 s",
                "161.28 MHz.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_I_177.91.gif",
                f"{d['heading']}, P-AIRCARS Stokes I at 177.91 MHz, 28 frames of 10 s",
                "177.91 MHz.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_I_179.19.gif",
                f"{d['heading']}, P-AIRCARS Stokes I at 179.19 MHz, 28 frames of 10 s",
                "179.19 MHz.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_I_195.84.gif",
                f"{d['heading']}, P-AIRCARS Stokes I at 195.84 MHz, 28 frames of 10 s",
                "195.84 MHz.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_I_197.12.gif",
                f"{d['heading']}, P-AIRCARS Stokes I at 197.12 MHz, 28 frames of 10 s",
                "197.12 MHz.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_I_216.31.gif",
                f"{d['heading']}, P-AIRCARS Stokes I at 216.31 MHz, 28 frames of 10 s",
                "216.31 MHz.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_I_217.59.gif",
                f"{d['heading']}, P-AIRCARS Stokes I at 217.59 MHz, 28 frames of 10 s",
                "217.59 MHz.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_I_239.35.gif",
                f"{d['heading']}, P-AIRCARS Stokes I at 239.35 MHz, 28 frames of 10 s",
                "239.35 MHz.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_I_240.63.gif",
                f"{d['heading']}, P-AIRCARS Stokes I at 240.63 MHz, 28 frames of 10 s",
                "240.63 MHz.",
                prefix=pfx,
            )
            + dated_section("P-AIRCARS, 24 coarse channels at the AIA time, with polarisation self-calibration", "2026-12-04 07:43", "2026-12-12 08:15")
            + (
                '<p class="note">Upstream P-AIRCARS with polarisation calibration, as in the 10 s full-Stokes section below, for all 24 coarse channels (12 pairs, 79–241 MHz). One 10 s full-Stokes image per 1.28 MHz channel, 03:52:26.5–03:52:36.5 UT, around AIA 193 Å at 03:52:30. Calibration and self-calibration on the full 280 s scan; Briggs 0, primary-beam corrected. Dynamic range: P-AIRCARS calc_solar_image_stat on Stokes I. Leakage: brightest |Q|, |U|, |V| pixel over the Stokes I peak. Computed 4 December 2026.</p>\n'
                '<ul class="note">'
                '<li>Stokes I peak brightness temperature is 0.9–1.1 MK in most channels. Exceptions: 98.56 MHz (1.54 MK) and 195.84–217.59 MHz (1.31–1.41 MK).</li>'
                '<li>98.56 MHz also has the lowest dynamic range (175) and the largest Q leakage (4.5 %). Its brightness comes from the polarisation self-calibration (section above); without it 98.56 MHz is 0.93 MK.</li>'
                '<li>Dynamic range is 475–739 from 107 to 197 MHz, 175–286 below 100 MHz and 291–461 from 216 to 241 MHz.</li>'
                '<li>|U| / I rises from about 0.5 % below 180 MHz to 2.2–2.8 % from 196 MHz up. |Q| / I and |V| / I stay at 0.4–2 % except at 79 and 98 MHz.</li>'
                '<li>Stokes V shows a small positive patch (about +1 to +2 % of the I peak) near (+300″, +400″) in most channels from 120 to 240 MHz. That is at the leakage level, so whether it is real circular polarisation is not confirmed.</li>'
                '</ul>\n'
            )
            + figure(
                media, "dec4_aia24_I.png",
                f"{d['heading']}, 24 coarse channels, P-AIRCARS Stokes I, 10 s at 03:52:26.5 UT, with AIA 193 Å",
                "Stokes I, one 10 s image per coarse channel. Rayleigh–Jeans brightness temperature with each channel's beam, 0–1.4 MK; contours at 50 % and 80 % of each channel's peak; circles at 1 and 2 solar radii. First panel: AIA 193 Å at 03:52:30 UT with every channel's 50 % contour, coloured by frequency.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_aia24_spectrum.png",
                f"{d['heading']}, 24 coarse channels, peak brightness temperature, dynamic range and leakage",
                "Peak Stokes I brightness temperature, dynamic range and peak |Q|, |U|, |V| over the I peak, per channel.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_aia24_V.png",
                f"{d['heading']}, 24 coarse channels, P-AIRCARS Stokes V in % of the Stokes I peak",
                "Stokes V in % of each channel's Stokes I peak, ±3 %; black: Stokes I 50 % contour.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_aia24_Q.png",
                f"{d['heading']}, 24 coarse channels, P-AIRCARS Stokes Q in % of the Stokes I peak",
                "Stokes Q, same scale.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_aia24_U.png",
                f"{d['heading']}, 24 coarse channels, P-AIRCARS Stokes U in % of the Stokes I peak",
                "Stokes U, same scale.",
                prefix=pfx,
            )
            + dated_section("P-AIRCARS full Stokes, 10 s", "2026-12-03 17:41", "2026-12-03 22:24")
            + (
                '<p class="note">Upstream P-AIRCARS (master ddd88cb40 plus three of our fixes), the same Cen A calibrator with polarisation calibration (cross-hand phase 25–40°, smooth across the band, nothing flagged), then self-calibration on the Sun. 28 maps of 10 s from 03:50:06 to 03:54:46 UT, Briggs 0, primary-beam corrected, one channel of each band shown. Stokes I in the colour table of the P-AIRCARS maps below (Rayleigh–Jeans brightness temperature, 0–1.4 MK, 50 % and 80 % contours); Q, U, V in Jy/beam, one scale per parameter for all frames. Circles at 1 and 2 solar radii. Dynamic range: P-AIRCARS calc_solar_image_stat, Stokes I peak over the RMS outside 50′ of the peak. Brightest pixel in Q, U and V: at most 3 % of the I peak in every channel.</p>\n'
                '<table class="days"><thead><tr><th>MHz</th><th>Stokes I DR, median (range)</th><th>median |Q| / |U| / |V| over I</th></tr></thead><tbody><tr><td>107.52</td><td>467 (292–492)</td><td>0.010 / 0.006 / 0.011</td></tr><tr><td>108.80</td><td>505 (296–540)</td><td>0.009 / 0.006 / 0.009</td></tr><tr><td>160.00</td><td>476 (375–525)</td><td>0.016 / 0.005 / 0.016</td></tr><tr><td>161.28</td><td>529 (400–596)</td><td>0.013 / 0.005 / 0.012</td></tr><tr><td>216.31</td><td>450 (378–503)</td><td>0.011 / 0.027 / 0.005</td></tr><tr><td>217.59</td><td>330 (311–349)</td><td>0.013 / 0.027 / 0.006</td></tr><tr><td>239.35</td><td>348 (311–441)</td><td>0.011 / 0.026 / 0.022</td></tr><tr><td>240.63</td><td>298 (267–326)</td><td>0.019 / 0.028 / 0.015</td></tr></tbody></table>\n'
            )
            + figure(
                media, "dec4_iquv_108.8.gif",
                f"{d['heading']}, P-AIRCARS Stokes I, Q, U, V at 108.80 MHz, 10 s frames",
                "108.80 MHz.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_iquv_161.28.gif",
                f"{d['heading']}, P-AIRCARS Stokes I, Q, U, V at 161.28 MHz, 10 s frames",
                "161.28 MHz.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_iquv_217.59.gif",
                f"{d['heading']}, P-AIRCARS Stokes I, Q, U, V at 217.59 MHz, 10 s frames",
                "217.59 MHz.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_iquv_240.63.gif",
                f"{d['heading']}, P-AIRCARS Stokes I, Q, U, V at 240.63 MHz, 10 s frames",
                "240.63 MHz.",
                prefix=pfx,
            )
            + dated_section("CASA with Cen A bandpass, against P-AIRCARS", "2026-12-01 18:39", "2026-12-02 00:07")
            + figure(
                media, "dec4_casa_vs_paircars.png",
                f"{d['heading']}, CASA SuperUniform with Cen A bandpass, P-AIRCARS and AIA 193 Å, "
                "108 / 162 / 217 / 240 MHz",
                "Left: CASA SuperUniform, Hogbom niter 8000, 582 × 0.5 s frames per band. "
                "The phase-only bandpass from Cen A 1133236576, solved against the P-AIRCARS sky "
                "model (GGSM through the tile beam, hyperdrive), is applied (amplitudes set to 1, "
                "calwt off), and the frames are imaged from CORRECTED_DATA. Mohan &amp; Oberoi 2017 "
                "5σ, Haslam 1982 at this pointing, mean of the kept frames, rotated by +15.0° to "
                "solar north. Middle: P-AIRCARS, one 280 s map (as below). Right: AIA 193 Å at "
                "03:52:27 UT with the CASA 50 % (dashed) and 80 % contours. Each radio panel has "
                "its own colour scale. Mohan 5σ kept 579 of 582 frames in every band. "
                "CASA peaks 1.14 / 1.26 / 1.17 / 0.94 MK; P-AIRCARS 1.00 / 0.91 / 1.38 / 0.99 MK. "
                "CASA / P-AIRCARS ratios: 1.14 / 1.39 / 0.85 / 0.95. "
                "Whole-Sun flux 3.39 / 7.97 / 12.91 / 8.72 solar flux units "
                "(T<sub>Sky</sub> 2576 / 859 / 354 / 257 K). Both pipelines show a disk at 108–217 "
                "MHz, with the brightest emission south-west of disk centre; at 217 and 240 MHz both "
                "show a second source in the east, near (−600″, 0). "
                "Position: the centroid of the CASA emission above 50 % of its peak lies 270 / 236 / "
                "205 / 280″ south-east of the P-AIRCARS one (375 / 320 / 276 / 380″ with the earlier "
                "bandpass, solved against a point source at the phase centre). The rest of the "
                "offset is not explained; it does not scale with frequency as ionospheric "
                "refraction would. "
                "240 MHz: 47 % of the CASA bandpass solutions fail the SNR cut; that map is patchy, "
                "with emission outside the disk. Mohan F(ν) = 37 / 16 / 48 / 620. "
                "Until 1 December 2026 the CASA flux used Oberoi 2017 Table 1 (a 2013 pointing), "
                "1.6–4× too cold a sky for this scan.",
                prefix=pfx,
            )
            + dated_section("P-AIRCARS", "2026-11-30 18:46", "2026-12-01 18:39")
            + figure(
                media, "dec4_paircars_aia.png",
                f"{d['heading']}, P-AIRCARS 108 / 162 / 217 / 240 MHz, AIA 193 Å with P-AIRCARS contours",
                "P-AIRCARS, bandpass and gains from Cen A 1133236576, then intensity "
                "self-calibration on the Sun. One Stokes I map per band over 280 s from "
                "03:50:06 UT, Briggs 0, primary-beam corrected, 1.28 MHz per channel. Top: "
                "Rayleigh–Jeans brightness temperature with each map's restoring beam, colour "
                "scale 0–1.4 million K. Bottom: AIA 193 Å (Fe XII) at 03:52:27 UT with that band's "
                "50 % (dashed) and 80 % contours. Peaks 1.00 / 0.91 / 1.38 / 0.99 MK at "
                "107.52 / 161.28 / 217.59 / 240.63 MHz (712 / 718 / 1158 / 833 Jy/beam). "
                "Beams 290″ × 259″, 205″ × 181″, 158″ × 137″, 144″ × 124″. All four bands are "
                "disks. At 217 and 240 MHz the brightest emission is on the west half, at about "
                "(+500″, −300″), with a second source near (−500″, +100″).",
                prefix=pfx,
            )
            + (
                '<p class="note">Calibration, self-calibration, apply, flagging and the '
                "dynamic spectrum finished on 29 November 2026; Stokes I imaging on 30 November, "
                "all four bands Successful. Products in /scratch/andre_csillaghy/paircars/out/"
                "1133236216_ch{84-85,125-126,169-170,187-188}.</p>\n"
            )
            + dated_section("Calibrator", "2026-11-30 18:46", "2026-12-02 00:07")
            + (
                '<p class="note">Catalogue calibrator: Cen A 1133236576, 03:56 UT, 6 min after '
                "the Sun scan, elevation 46° (76° on 1 December). Metafits delay centre "
                "13h10m37s −39d53m26s, 4.2° from NGC 5128. Both CASA and P-AIRCARS take their "
                "bandpass from this scan. The CASA bandpass is solved against the same sky model "
                "P-AIRCARS uses (its own hyperdrive step), still phase-only. Solutions failing SNR 3: "
                "9 / 9 / 17 / 47 % at 108 / 162 / 217 / 240 MHz, median phase scatter across "
                "channels 1.8 / 2.0 / 6.4 / 42° (against a point source: 11 / 16 / 31 / 56 %, "
                "1.8 / 2.2 / 7.1 / 58°; 1 December with the sky model: 2 / 3 / 2 / 13 %).</p>\n"
            )
            + figure(
                media, "dec4_cena_selfcheck.png",
                "Cen A 1133236576, 4 December 2015 03:56 UT, imaged with the CASA and the "
                "P-AIRCARS bandpass, 108 / 162 / 217 / 240 MHz",
                "Cen A imaged with each bandpass applied to the calibrator itself. Briggs 0, 40″ "
                "cells, Hogbom niter 3000, phase centre NGC 5128 (cyan cross). Top: CASA phase-only "
                "bandpass solved against a 1 Jy point source at the phase centre (the first CASA "
                "maps): the whole double is shifted by about 256″ so that the north-east lobe lies "
                "on NGC 5128; peak/rms 426 / 342 / 155 / 41. Middle: the same solve against the "
                "P-AIRCARS sky model, as now used for the CASA Sun maps: NGC 5128 between the lobes, "
                "aligned with P-AIRCARS to within one 40″ pixel; peak/rms 577 / 611 / 217 / 57. "
                "Bottom: the P-AIRCARS bandpass (Jy/beam), peaks 296 / 227 / 71 / 53 Jy/beam, "
                "peak/rms 671 / 775 / 359 / 231. CASA amplitudes are set to 1, so their scale is "
                "uncalibrated.",
                prefix=pfx,
            )
            + pointing_figure(media, d, prefix=pfx)
            + dated_section("P-AIRCARS steps", "2026-12-01 18:39")
            + figure(
                media, "dec4_paircars_ds.png",
                f"{d['heading']}, P-AIRCARS dynamic spectra after solutions ",
                "Stokes I dynamic spectra after calibrator bandpass and solar self-cal. "
                "Quiet Sun, GOES at background. Mean about 0.17 / 0.12 / 0.06 / 0.04 million K "
                "at 108 / 162 / 217 / 240 MHz (this is the mean visibility scale, not a map).",
                prefix=pfx,
            )
            + figure(
                media, "dec4_paircars_cal_amp.png",
                "Cen A bandpass amplitude, 108 MHz, first nine tiles ",
                "P-AIRCARS bandpass on Cen A 1133236576, channels 84–85. "
                "Amplitudes 0.6–1.0, flat across the 1.28 MHz pair.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_paircars_cal_phase.png",
                "Cen A bandpass phase, 108 MHz, first nine tiles ",
                "Same table, phase versus frequency. Phases constant across the pair.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_paircars_gcal_amp.png",
                "Solar self-cal amplitude versus time, 108 MHz, first nine tiles ",
                "Five solutions over 250 s from 03:50:05.75 UT. Most tiles near gain 1. "
                "Tile015 amplitude about 0.4: that tile is 100 % flagged on both Cen A and the Sun.",
                prefix=pfx,
            )
            + figure(
                media, "dec4_paircars_gcal_phase.png",
                "Solar self-cal phase versus time, 108 MHz, first nine tiles ",
                "Tile015 phase drifts; the other tiles shown here are stable. "
                "Calibrator field flagged 6.5 %; Sun 10.6 % (channel 84).",
                prefix=pfx,
            )
        )
    if d["obsid"] == "1132976944":
        return head_block + '<h2 class="section">CASA with Cen A bandpass, against P-AIRCARS</h2>\n' + figure(
            media, "dec1_casa_vs_paircars.png",
            f"{d['heading']}, CASA SuperUniform with Cen A bandpass, P-AIRCARS and AIA 193 Å, "
            "108 / 162 / 217 / 240 MHz",
            "Left: CASA SuperUniform, Hogbom niter 8000, 582 × 0.5 s frames per band. "
            "The phase-only bandpass from Cen A 1132966928, solved against the P-AIRCARS sky model "
            "(GGSM through the tile beam, hyperdrive), is applied (amplitudes set to 1, calwt off), "
            "and the frames are imaged from CORRECTED_DATA. Mohan &amp; Oberoi 2017 5σ, Haslam 1982 at "
            "this pointing, mean of the kept frames, rotated by +16.2° to solar north. "
            "Middle: P-AIRCARS, one 280 s map (as below). Right: AIA 193 Å at 03:51:15 UT with the "
            "CASA 50 % (dashed) and 80 % contours. Each radio panel has its own colour scale. "
            "Mohan 5σ kept 579 of 582 frames in every band. "
            "CASA peaks 1.28 / 1.43 / 1.61 / 0.80 MK; P-AIRCARS 0.98 / 0.91 / 1.58 / 1.24 MK. "
            "CASA / P-AIRCARS ratios: 1.30 / 1.56 / 1.03 / 0.64. "
            "Whole-Sun flux 3.63 / 8.05 / 13.4 / 8.97 solar flux units. "
            "Both pipelines show a disk in all four bands. At 162–240 MHz both show the compact "
            "source on the north-west limb, on the bright 193 Å emission, and both show the "
            "brightest emission south of disk centre at 108 MHz. The cause of the band-dependent "
            "peak ratio is not established. "
            "Position: the centroid of the CASA emission above 50 % of its peak lies 83 / 104 / 98 / "
            "103″ from the P-AIRCARS one, mostly to the south (195 / 197 / 177 / 172″ with the "
            "earlier bandpass, solved against a point source at the phase centre). The rest of the "
            "offset is not explained.",
            prefix="../",
        ) + '<h2 class="section">P-AIRCARS</h2>\n' + figure(
            media, "dec1_paircars_aia.png",
            f"{d['heading']}, P-AIRCARS 108 / 162 / 217 / 240 MHz, AIA 193 Å with P-AIRCARS contours",
            "P-AIRCARS, bandpass and gains from Cen A 1132966928, then intensity self-calibration "
            "on the Sun. One Stokes I map per band over 280 s from 03:48:54 UT, Briggs 0, "
            "primary-beam corrected, 1.28 MHz per channel. Top: Rayleigh–Jeans brightness "
            "temperature with each map's restoring beam, colour scale 0–1.6 million K. "
            "Bottom: AIA 193 Å (Fe XII) at 03:51:15 UT with that band's 50 % (dashed) and 80 % "
            "contours. Peaks 0.98 / 0.91 / 1.58 / 1.24 MK at 107.52 / 161.28 / 217.59 / 240.63 MHz "
            "(682 / 706 / 1289 / 1028 Jy/beam). Beams 283″ × 259″, 201″ × 181″, 155″ × 136″, "
            "141″ × 124″. All four bands are disks. At 217 and 240 MHz the peak is a compact "
            "source at about (+750″, +500″), on the bright 193 Å emission at the north-west limb; "
            "it is also present at 162 MHz. At 108 MHz the brightest emission lies south of "
            "disc centre.",
            prefix="../",
        ) + (
            '<p class="note">Runs on calculon, 30 November 2026, all four bands Successful '
            "(Prefect flows paircars_20261130172515484, …479, …521655, …530295). "
            "Products in /scratch/andre_csillaghy/paircars/out/"
            "1132976944_ch{84-85,125-126,169-170,187-188}.</p>\n"
        ) + '<h2 class="section">Calibrator</h2>\n' + (
            '<p class="note">Catalogue calibrator: Cen A 1132966928, 01:02 UT, 2.8 h before noon. '
            "Metafits delay centre 13h26m51s −40d20m, about 2.7° from NGC 5128. "
            "Same delay-centre offset as on 3 and 4 December. "
            "Both CASA and P-AIRCARS take their bandpass from this scan. P-AIRCARS solves on 32 s "
            "(01:02:31–01:03:03 UT) against a Cen A sky model, applies the result to the Sun, "
            "then self-calibrates. The CASA bandpass is now solved over the whole 112 s against the "
            "same sky model (P-AIRCARS's own hyperdrive step), still phase-only. Solved against a "
            "point source, as at first, it moved Cen A by about 256″ (north-east lobe onto "
            "NGC 5128) and, with it, the Sun.</p>\n"
        ) + figure(
            media, "dec1_cena_selfcheck.png",
            "Cen A 1132966928, 1 December 2015 01:02 UT, imaged with the CASA and the P-AIRCARS "
            "bandpass, 108 / 162 / 217 / 240 MHz",
            "Cen A imaged with each pipeline's own bandpass applied to the calibrator itself. "
            "Briggs 0, 40″ cells, Hogbom niter 3000, phase centre NGC 5128 (cyan cross). Top: the "
            "CASA phase-only bandpass solved against the P-AIRCARS sky model, as used for the CASA "
            "Sun maps (amplitudes set to 1, so the scale is uncalibrated). Peak/rms "
            "807 / 401 / 542 / 222. Bottom: the P-AIRCARS bandpass (Jy/beam). Peaks "
            "522 / 336 / 171 / 151 Jy/beam; peak/rms 1019 / 572 / 1098 / 403. Both show the inner "
            "double lobes along position angle ≈ 55°, with NGC 5128 between them and the north-east "
            "lobe brightest (256–283″ from NGC 5128).",
            prefix="../",
        ) + pointing_figure(media, d, prefix="../")
    if d["obsid"] == "1133581016":
        return head_block + figure(
            media, "dec8_ours_mean.png",
            f"{d['heading']}, 108 / 162 / 217 / 240 MHz ",
            "CASA SuperUniform, mean of 583 × 0.5 s. Haslam 1982 at this pointing. "
            "Peaks 0.69 / 0.82 / 2.69 / 0.75 million K. "
            "Whole-Sun flux 2.79 / 6.39 / 11.66 / 8.29 solar flux units. "
            "Mohan F(ν) = 28 / 12 / 453 / 372. 108 and 162 MHz are disks. "
            "217 MHz is not a disk.",
            prefix="../",
        ) + figure(
            media, "dec8_casa_vs_paircars.png",
            f"{d['heading']}, CASA SuperUniform and P-AIRCARS, 108 / 162 / 217 / 240 MHz ",
            "CASA SuperUniform, mean of 583 × 0.5 s, against P-AIRCARS, "
            "one map over the scan, with AIA 193 Å (Fe XII). "
            "Radio colour scale 0–1.10 million K. "
            "Peaks CASA 0.68 / 0.82 / 2.69 / 0.75 MK; P-AIRCARS 0.72 / 0.69 / 0.80 / 0.79 MK. "
            "White contours on P-AIRCARS and AIA are the CASA 50 % and 80 %.",
            prefix="../",
        ) + pointing_figure(media, d, prefix="../")
    if d["obsid"] == "1089174016":
        return head_block + figure(
            media, "jul12_vira_aia.png",
            f"{d['heading']}, CASA 108 / 162 / 217 / 240 MHz with Vir A bandpass, and AIA 193 Å",
            "CASA SuperUniform, Mohan mean of 24 × 10 s (24 of 24 frames kept in every band), "
            "phase-only bandpass from Vir A (1089193288, 12 July 09:41 UT, +5.4 h) solved against "
            "the GGSM sky model, phase centre at the Sun. Haslam 1982 at this pointing. "
            "Peaks 0.41 / 0.54 / 0.81 / 0.57 MK; whole-Sun flux 1.36 / 3.41 / 6.30 / 5.99 solar "
            "flux units. One colour scale, 0–0.9 MK; contours at 50 % and 80 % of each band's "
            "peak. Bottom: AIA 193 Å (Fe XII) at 04:21:30 UT with those contours. A compact source "
            "just beyond the west limb at about (+1200″, −450″) at 162–240 MHz, above the bright "
            "active region near (+900″, −300″) in AIA. The emission centroid lies 120–200″ west "
            "of Sun centre in every band (not explained).",
            prefix="../",
        ) + figure(
            media, "jul12_calibrated.png",
            f"{d['heading']}, uncalibrated, 3C444, Vir A, and Vir A imaged at the Sun",
            "The same scan four ways, each panel scaled to its own peak, white cross at the centroid "
            "of the emission above 50 %. Row 1: DATA column, no bandpass (Mohan 5σ kept 1 / 24 / 24 "
            "/ 18 frames; peaks 215 / 4.6 / 48 / 65 MK, not physical). Row 2: 3C444 bandpass "
            "(1089154616, 11 July 22:56 UT, −5.4 h). Row 3: Vir A bandpass. Rows 1–3 are imaged at "
            "the tile pointing, 3.4° from the Sun; with the standard gridder (no w-projection) "
            "the w-term moves the Sun about 370″ towards the zenith, here south (centroid "
            "−380 to −450″). Row 4: Vir A, imaged at the Sun (centroid −16 to −86″). 3C444 and "
            "Vir A give the same Sun; the Vir A bandpass is cleaner (2.3 % of solutions flagged, "
            "phase scatter below 1.5° across channels; 3C444 16 / 3 / 22 / 37 % flagged).",
            prefix="../",
        ) + figure(
            media, "jul12_cal_selfcheck.png",
            f"{d['heading']}, 3C444 and Vir A imaged with their own bandpass",
            "Each calibrator imaged with its own phase-only bandpass (CASA, Briggs 0, 40″ cells). "
            "Both land within one pixel of their catalogue positions in all four bands; "
            "peak / rms 203–330 (3C444) and 640–1017 (Vir A). Amplitudes are not flux-calibrated.",
            prefix="../",
        ) + pointing_figure(media, d, prefix="../")
    mapped_2014 = {
        "1093148224": (
            "aug27_ours_mean.png",
            "CASA SuperUniform, 30 × 10 s, DATA column (no calibrator applycal). "
            "Haslam 1982 at this pointing, Mohan mean. "
            "Mohan 5σ kept 30 / 30 / 29 / 30 of 30 frames. "
            "Peaks 161 / 23.1 / 37.4 / 13.2 MK on this uncalibrated scale.",
        ),
        "1094959208": (
            "sep17_ours_mean.png",
            "CASA SuperUniform, 30 × 10 s, DATA column (no calibrator applycal). "
            "Haslam 1982 at this pointing, Mohan mean. "
            "Mohan 5σ kept 29 / 27 / 26 / 12 of 30 frames. "
            "Peaks 2.02 / 21.0 / 183 / 302 MK on this uncalibrated scale. "
            "108 MHz is a filled disk.",
        ),
        "1097380880": (
            "oct15_ours_mean.png",
            "CASA SuperUniform, 30 × 10 s, DATA column (no calibrator applycal). "
            "Haslam 1982 at this pointing, Mohan mean. "
            "Mohan 5σ kept 19 / 27 / 29 / 7 of 30 frames. "
            "Peaks 104 / 106 / 124 / 1126 MK on this uncalibrated scale.",
        ),
    }
    if d["obsid"] in mapped_2014:
        png, cap = mapped_2014[d["obsid"]]
        return head_block + figure(
            media, png,
            f"{d['heading']}, 108 / 162 / 217 / 240 MHz",
            cap,
            prefix="../",
        ) + pointing_figure(media, d, prefix="../")
    if d["obsid"] == "1111376776":
        return head_block + figure(
            media, "march26_mean.png",
            f"{d['heading']}, 108 / 162 / 217 / 240 MHz ",
            "CASA SuperUniform, time-average of 0.5 s brightness-temperature images. "
            "Haslam 1982 at this pointing. Mohan 5σ kept 38 / 583 / 225 / 2 of 586 frames "
            "at 108 / 162 / 217 / 240 MHz. Peaks 421 / 3.85 / 368 / 360 MK. "
            "Whole-Sun flux 2.63 / 5.83 / 6.58 / 5.11 solar flux units. "
            "Each panel scaled to its own peak.",
            prefix="../",
        ) + figure(
            media, "march26_casa_vs_paircars.png",
            f"{d['heading']}, CASA SuperUniform and P-AIRCARS, 108 / 162 / 217 / 240 MHz ",
            "CASA SuperUniform Mohan mean against P-AIRCARS, one map over the scan, "
            "with AIA 193 Å (Fe XII). Radio colour scale 0–3.90 million K. "
            "Peaks CASA 420 / 3.85 / 368 / 360 MK (Mohan 5σ kept 38 / 583 / 225 / 2 of 586); "
            "P-AIRCARS 0.53 / 3.44 / 2.18 / 1.42 MK. "
            "White contours on P-AIRCARS and AIA are the CASA 50 % and 80 %.",
            prefix="../",
        ) + pointing_figure(media, d, prefix="../")
    return head_block + pointing_figure(media, d, prefix="../")


CRATE_DIR = ROOT / "configs/quiet/crates"


def _crate_size(n: int) -> str:
    for u in ("B", "kB", "MB", "GB", "TB"):
        if n < 1000 or u == "TB":
            return f"{n:.0f} {u}" if u == "B" else f"{n:.1f} {u}"
        n /= 1000
    return str(n)


def provenance_box(obsid: str) -> str:
    """'Data and provenance' section read from the RO-Crate configs/quiet/crates/<obsid>/
    (built on calculon by scripts/rocrate/crate.py); the crate folder is copied to the gallery
    under crates/<obsid>/ and linked. configs/quiet/provenance/<obsid>.json holds only the
    section's "added"/"updated" stamps. Empty if the observation has no crate."""
    p = PROV_DIR / f"{obsid}.json"
    crate = CRATE_DIR / obsid
    meta = crate / "ro-crate-metadata.json"
    if not (p.exists() and meta.exists()):
        return ""
    j = json.loads(p.read_text())
    graph = {x["@id"]: x for x in json.loads(meta.read_text())["@graph"]}
    dest = SITE / "crates" / obsid
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(crate, dest, copy_function=shutil.copy2)
    root = graph["./"]
    pieces = [graph[x["@id"]] for x in root["hasPart"] if x["@id"].startswith("#")]
    rows = "".join(
        f"<tr><td>{e(x['name'])}</td><td>{e(graph[x['contentLocation'][0]['@id']]['name'])}</td>"
        f"<td style=\"text-align:right\">{_crate_size(x['contentSize'])}</td></tr>"
        for x in pieces
    )
    facts_rows = []
    for ref in root.get("mentions", []):
        run = graph[ref["@id"]]
        facts_rows.append(("Maps made by", run["name"]))
        for i in run.get("instrument", []):
            sw = graph.get(i["@id"], {})
            if sw.get("softwareVersion"):
                facts_rows.append(("Code", f"{sw['name']}, commit {sw['softwareVersion']}"))
        if run.get("endTime"):
            facts_rows.append(("Run finished", run["endTime"].replace("T", " ")[:16]))
    facts_rows.append(("Full record", f'<a href="../crates/{obsid}/ro-crate-preview.html">inputs, outputs, exact command, '
                                      f"file lists</a> (RO-Crate, updated {root['dateModified'][:10]})"))
    dl = "".join(f"<div><dt>{e(k)}</dt><dd>{v if k == 'Full record' else e(v)}</dd></div>" for k, v in facts_rows)
    return (
        dated_section("Data and provenance", j["added"], j.get("updated"))
        + '<p class="note">Where each piece of data behind these maps is kept, and how the maps were made. '
        "The data stay on the FHNW cluster calculon.</p>\n"
        + '<table class="prov"><thead><tr><th>Piece</th><th>Kept on</th><th style="text-align:right">Size</th>'
        f"</tr></thead><tbody>{rows}</tbody></table>\n"
        + f'<dl class="facts">{dl}</dl>\n'
    )


# Sections of hand-written pages that a later run replaced or that use a method no longer
# in the pipeline (André, 28 Dec 2026: "remove the things that have no value any more, e.g.
# failed runs"). They stay in git history. Title -> (replacement note or "").
RETIRED_SECTIONS = {
    "1133236216": {   # 4 Dec 2015: replaced by the 20 Dec run with the Cen A flags kept (top section)
        "P-AIRCARS without polarisation self-calibration, 24 coarse channels": "Cen A flags cleared",
        "P-AIRCARS Stokes I movies, 10 s": "Cen A flags cleared (98.56 MHz 1.46 MK against 1.05 MK at 97.28 MHz)",
        "P-AIRCARS, 24 coarse channels at the AIA time, with polarisation self-calibration": "Cen A flags cleared",
        "P-AIRCARS full Stokes, 10 s": "first full-Stokes run, Cen A flags cleared",
        "CASA with Cen A bandpass, against P-AIRCARS": "CASA is no longer part of the pipeline",
        "P-AIRCARS": "first run (30 Nov 2026), one map per band",
    },
    FIG4_NOON: {      # 3 Dec 2015: the 03:39 scan has the pipeline page now
        "03:39–03:44 UT": "",
    },
}


def retire_sections(obsid: str, html_: str) -> str:
    """Drop the retired sections of a page; one note lists what was removed and why."""
    gone = RETIRED_SECTIONS.get(obsid)
    if not gone:
        return html_
    parts = re.split(r'(?=<h2 class="section"[^>]*>)', html_)
    keep, removed = [], []
    for part in parts:
        m = re.match(r'<h2 class="section"[^>]*>(.*?)</h2>', part, re.S)
        title = re.sub(r"<[^>]+>", "", m.group(1)).strip() if m else None
        if title in gone:
            removed.append(f"{title} ({gone[title]})" if gone[title] else title)
        else:
            keep.append(part)
    if not removed:
        return html_
    note = ('<p class="note">Removed from this page because a later run replaced them: '
            + "; ".join(e(r) for r in removed) + ". They remain in the gallery's git history.</p>\n")
    if obsid == FIG4_NOON:
        note = (f'<p class="note">The 03:39 scan of this day (Sharma &amp; Oberoi 2020, Figure 4) '
                f'went through the pipeline: <a href="{FIG4_OBSID}.html">its page</a>.</p>\n')
    return keep[0] + note + "".join(keep[1:])


def day_page(d: dict, prev: dict | None, nxt: dict | None, media: dict[str, str]) -> str:
    title = fmt_date(d["date"]) if d["obsid"] == FIG4_NOON else d["heading"]
    body = retire_sections(d["obsid"], day_body(d, media))
    return (
        head(f"{title} · Quiet Sun", root="..")
        + nav(root="..")
        + f'<main class="wrap">{body}{provenance_box(d["obsid"])}{pager_html(prev, nxt)}</main>'
        + foot()
    )


def fig4_page(media: dict[str, str], noon: dict | None) -> str:
    p = "../"
    back = f'{noon["obsid"]}.html' if noon else "../index.html"
    if generated(FIG4_OBSID):
        # Pipeline page (André, 28 Dec 2026); the CASA / Rapthor comparison below is retired.
        d = dict(FIG4_EVENT, heading=FIG4_HEADING)
        head_block = (f'<p class="kicker">Quiet Sun</p>\n<h1>{e(FIG4_HEADING)}</h1>\n'
                      f'{facts(FIG4_EVENT, qs_page.facts_extra(FIG4_OBSID))}\n'
                      '<p class="note">Sharma &amp; Oberoi 2020, Figure 4 scan.</p>\n')
        page = qs_page.body(d, head_block, media, "", prefix=p)
        if page:
            return (head(f"{FIG4_HEADING} · Quiet Sun", root="..") + nav(root="..")
                    + f'<main class="wrap">{page}<p class="note"><a href="{back}">Noon scan of this day</a></p></main>'
                    + foot())
    body = [
        f"""<p class="kicker">Quiet Sun</p>
<h1>{e(FIG4_HEADING)}</h1>
{facts(FIG4_EVENT, EXTRAS[FIG4_OBSID])}
""",
        figure(
            media, "fig4_vs_paircars.png",
            "Published maps, remake, P-AIRCARS self-cal, P-AIRCARS calibrator-only, AIA 193 Å ",
            "AIA 193 Å (Fe XII) is the EUV reference. "
            "Peaks at 108 MHz: 0.89 / 0.89 / 0.82 / 0.83 million K. "
            "At 162 MHz: 0.99 / 1.01 / 0.88 / 0.90. At 217 and 240 MHz P-AIRCARS is noise.",
            prefix=p,
        ),
        figure(
            media, "rapthor_1133149192_ch84_A.png",
            "P-AIRCARS without and with self-cal, rapthor cycles 1 and 3, AIA 193 Å",
            "Rapthor, phase-only self-calibration in one direction, 3 cycles, on the P-AIRCARS "
            "calibrated visibilities without self-cal (3C444 1133161488), coarse channel 84, "
            "107.5 MHz, one map over the scan. Same 3C444 flux scale in all panels; AIA 193 Å with "
            "50 % / 80 % contours. Peaks 0.83 / 0.82 / 0.79 / 0.87 million K; flux within 2 R☉ "
            "28.3 / 27.5 / 27.0 / 27.6 kJy. Rapthor cycle 1 matches P-AIRCARS without self-cal; "
            "by cycle 3 the 80 % contour covers only the southern ridge.",
            prefix=p,
        ),
        figure(
            media, "fig4_his_mean.png",
            "Published mean of 570 frames ",
            "Published maps, mean of 570 frames. Peaks 0.89 / 1.00 / 1.06 / 0.62 million K "
            "(paper captions 0.92 / 1.20 / 1.50 at 108 / 162 / 217 MHz).",
            prefix=p,
        ),
        figure(
            media, "fig4_ours_mean.png",
            "Our remake, mean of 570 frames ",
            "Our remake, mean of 570 SuperUniform frames. Peaks 0.89 / 1.01 / 1.10 / 0.63 million K. "
            "Each panel scaled to its own peak.",
            prefix=p,
        ),
        figure(
            media, "fig4_his_vs_ours.png",
            "Published maps and remake, same colour scale ",
            "Published maps (top) and remake (bottom), 0–1.7 million K, celestial north as in the FITS.",
            prefix=p,
        ),
        figure(
            media, "fig4_diff.png",
            "Remake minus published maps ",
            "Remake minus published maps. Peak |Δ| 0.01 / 0.03 / 0.05 / 0.02 million K. Red: we are hotter.",
            prefix=p,
        ),
        figure(
            media, "fig4_paper.png",
            "MWA, FORWARD, AIA 193 ",
            "MWA (published frames, Mohan then mean), FORWARD, AIA 193. MWA peaks 0.89 / 1.00 / 1.06 million K; "
            "FORWARD 1.66 / 1.69 / 1.70 million K.",
            prefix=p,
        ),
        figure(
            media, "fig4_ours_strip_108.png",
            "108 MHz half-second frames ",
            "108 MHz, sample of the 570 half-second frames. Peak about 0.90 million K on each.",
            prefix=p,
        ),
        figure(
            media, "fig4_ours_strip_162.png",
            "162 MHz half-second frames ",
            "162 MHz, sample of the 570 half-second frames.",
            prefix=p,
        ),
        figure(
            media, "fig4_ours_strip_217.png",
            "217 MHz half-second frames ",
            "217 MHz, sample of the 570 half-second frames.",
            prefix=p,
        ),
        figure(
            media, "fig4_ours_strip_240.png",
            "240 MHz half-second frames ",
            "240 MHz, sample of the 570 half-second frames.",
            prefix=p,
        ),
        figure(
            media, "compare_flux.png",
            "Whole-Sun flux at four frequencies ",
            "Whole-Sun flux at this pointing: 2.9 / 6.5 / 11.7 / 8.2 solar flux units "
            "at 108 / 162 / 217 / 240 MHz (Haslam 1982 sky). Grey: Oberoi 2013 table, a different day.",
            prefix=p,
        ),
        figure(
            media, "fig4_162_vs_paircars.png",
            "162 MHz versus P-AIRCARS at 145.9 MHz ",
            "162 MHz (published maps, remake) against P-AIRCARS at 145.9 MHz (pair 113–114).",
            prefix=p,
        ),
        figure(
            media, "fig4_raw_scanmean.png",
            "P-AIRCARS visibilities, 280 s CASA mean ",
            "P-AIRCARS-calibrated visibilities, CASA SuperUniform, 280 s mean, Jy/beam. Not the 570-frame T_B mean.",
            prefix=p,
        ),
        figure(
            media, "fig4_snap_rohit_vs_casa.png",
            "One 0.5 s snapshot, published CORRECTED_DATA versus applycal of Cen A ",
            "One 0.5 s snapshot, 03:42:04 UT, 108 MHz, same Jy/beam scale. "
            "Published CORRECTED_DATA 36 Jy/beam; CASA applycal of the 2020 Cen A table 12 Jy/beam.",
            prefix=p,
        ),
        pointing_figure(media, FIG4_EVENT, prefix=p),
        f'<div class="pager"><a href="{back}">{e(noon["heading"]) if noon else "Catalogue"}</a>'
        f'<a href="../images.html">All images</a></div>',
    ]
    return (
        head(f"{FIG4_HEADING} · Quiet Sun", root="..")
        + nav(root="..")
        + f'<main class="wrap">{"".join(body)}</main>'
        + foot()
    )


def atlas_scan(obsid: str, heading: str, href: str, media: dict[str, str]) -> str:
    rec = None if generated(obsid) else ATLAS.get(obsid)
    if not rec:
        key = f"qs/{obsid}/25_pc_aia24_maps.png"
        if key not in media:
            return ""
        rec = {"thumb": key, "alt": f"{heading}, P-AIRCARS, all channels",
               "caption": "P-AIRCARS Stokes I of every coarse channel, mean over the scan; "
                          "first panel AIA 193 Å with every channel's 50 % contour."}
    img = figure(media, rec["thumb"], rec["alt"], rec["caption"])
    if not img:
        return ""
    if rec.get("thumb2"):
        img += figure(media, rec["thumb2"], rec["alt2"], rec["caption2"])
    return (
        f'<h2 class="section">{e(heading)}</h2>\n'
        + img
        + f'<p class="note"><a href="{href}">{e(heading)}</a></p>'
    )


def images_page(media: dict[str, str], days: list[dict]) -> str:
    blocks = [
        '<p class="kicker">Quiet Sun</p>\n',
        "<h1>Images</h1>\n",
        '<p class="lede">Mapped scans in catalogue order. Further plots are on each day.</p>\n',
    ]
    shown_fig4 = False
    for d in days:
        if d["date"] == FIG4_DATE and not shown_fig4:
            blocks.append(
                atlas_scan(FIG4_OBSID, FIG4_HEADING, f"o/{FIG4_OBSID}.html", media)
            )
            shown_fig4 = True
        if d["status"] != "mapped":
            continue
        href = f'o/{d["obsid"]}.html'
        if d["obsid"] == FIG4_NOON:
            href += "#noon"
        blocks.append(atlas_scan(d["obsid"], d["heading"], href, media))
    return (
        head("Images · Quiet Sun")
        + nav(current="images")
        + f'<main class="wrap">{"".join(blocks)}</main>'
        + foot()
    )


def runs_page() -> str:
    return (
        head("Runs · Quiet Sun")
        + nav(current="runs")
        + """<main class="wrap-wide">
<p class="kicker">MWA</p>
<h1>Runs</h1>
<table class="days">
<thead><tr><th>Time</th><th>Observation</th><th>What</th><th>Result</th></tr></thead>
<tbody>
<tr>
  <td>3 December 2015, 03:39–03:44 UT</td>
  <td class="mono">1133149192</td>
  <td>CASA SuperUniform, Hogbom niter 8000, 570 × 0.5 s, Mohan 5σ, scan mean</td>
  <td>0.89 / 1.01 / 1.10 / 0.63 million K</td>
</tr>
<tr>
  <td>3 December 2015, 03:39–03:44 UT</td>
  <td class="mono">1133149192</td>
  <td>P-AIRCARS, 4 s, 3C444 1133161488, pairs 84–85, 125–126, 169–170, 187–188</td>
  <td>Disk at 108 and 162 MHz. Noise at 217 and 240 MHz.</td>
</tr>
<tr>
  <td>3 December 2015, 03:39–03:44 UT</td>
  <td class="mono">1133149192</td>
  <td>P-AIRCARS pair 113–114, 145.9 MHz, same 4 s recipe</td>
  <td>Disk. Peak 1.04 million K (self-cal), 0.82 (calibrator only).</td>
</tr>
<tr>
  <td>3 December 2015, 03:39–03:44 UT</td>
  <td class="mono">1133149192</td>
  <td>Rapthor (rapthor-mwa), phase-only self-cal, one direction, 3 cycles, channel 84, on P-AIRCARS 3C444-calibrated visibilities</td>
  <td>Disk. Peak 0.87 million K, 27.6 kJy within 2 R☉ (P-AIRCARS 0.82, 27.5 kJy).</td>
</tr>
<tr>
  <td>3 December 2015, 03:39–03:44 UT</td>
  <td class="mono">1133149192</td>
  <td>Haslam 1982 sky at this pointing, 4×4 array factor</td>
  <td>2.9 / 6.5 / 11.7 / 8.2 solar flux units</td>
</tr>
<tr>
  <td>3 December 2015, 03:49–03:54 UT</td>
  <td class="mono">1133149792</td>
  <td>Published SuperUniform FITS, 570 × 0.5 s, Mohan 5σ, Haslam 1982 at this pointing</td>
  <td>1.15 / 1.43 / 1.39 / 0.78 MK. F(ν) = 41 / 302 / 49 / 103.</td>
</tr>
<tr>
  <td>4 December 2015, 03:49–03:54 UT</td>
  <td class="mono">1133236216</td>
  <td>CASA SuperUniform, Hogbom niter 8000, 582 × 0.5 s, Cen A 1133236576 phase-only bandpass against the P-AIRCARS sky model, Mohan 5σ, Haslam 1982 at this pointing</td>
  <td>Peaks 1.14 / 1.26 / 1.17 / 0.94 MK. Kept 579 / 579 / 579 / 579 of 582 frames. 240 MHz is patchy.</td>
</tr>
<tr>
  <td>4 December 2015, 03:49–03:54 UT</td>
  <td class="mono">1133236216</td>
  <td>P-AIRCARS, 280 s, Cen A 1133236576, pairs 84–85 / 125–126 / 169–170 / 187–188</td>
  <td>1.00 / 0.91 / 1.38 / 0.99 million K (Rayleigh–Jeans).</td>
</tr>
<tr>
  <td>8 December 2015, 03:36–03:41 UT</td>
  <td class="mono">1133581016</td>
  <td>CASA SuperUniform, Hogbom niter 8000, 583 × 0.5 s, Mohan 5σ, Haslam 1982 at this pointing</td>
  <td>0.69 / 0.82 / 2.69 / 0.75 million K. F(ν) = 28 / 12 / 453 / 372.217 MHz is not a disk.</td>
</tr>
<tr>
  <td>8 December 2015, 03:36–03:41 UT</td>
  <td class="mono">1133581016</td>
  <td>P-AIRCARS, 280 s, Cen A 1133571896, pairs 84–85 / 125–126 / 169–170 / 187–188</td>
  <td>0.72 / 0.69 / 0.80 / 0.79 million K (Rayleigh–Jeans).</td>
</tr>
<tr>
  <td>26 March 2015, 03:46–03:50 UT</td>
  <td class="mono">1111376776</td>
  <td>CASA SuperUniform, Hogbom niter 8000, 586 × 0.5 s, Mohan 5σ, Haslam 1982 at this pointing</td>
  <td>Peaks 421 / 3.85 / 368 / 360 MK. Kept 38 / 583 / 225 / 2 of 586 frames.</td>
</tr>
<tr>
  <td>26 March 2015, 03:46–03:50 UT</td>
  <td class="mono">1111376776</td>
  <td>P-AIRCARS, 280 s, 3C444 1111367952, four pairs</td>
  <td>0.53 / 3.44 / 2.18 / 1.42 million K (Rayleigh–Jeans).</td>
</tr>
<tr>
  <td>1 December 2015, 03:48–03:53 UT</td>
  <td class="mono">1132976944</td>
  <td>CASA SuperUniform, Hogbom niter 8000, 582 × 0.5 s, Cen A 1132966928 phase-only bandpass against the P-AIRCARS sky model, Mohan 5σ, Haslam 1982 at this pointing</td>
  <td>Peaks 1.28 / 1.43 / 1.61 / 0.80 MK. Kept 579 / 579 / 579 / 579 of 582 frames.</td>
</tr>
<tr>
  <td>1 December 2015, 03:48–03:53 UT</td>
  <td class="mono">1132976944</td>
  <td>P-AIRCARS, 280 s, Cen A 1132966928, pairs 84–85 / 125–126 / 169–170 / 187–188</td>
  <td>0.98 / 0.91 / 1.58 / 1.24 million K (Rayleigh–Jeans).</td>
</tr>
</tbody>
</table>
<p class="note">
  Weighting SuperUniform, not Briggs. Conversion Mohan &amp; Oberoi 2017, not a 2022 scale factor.
  P-AIRCARS is a separate column, not inside the CASA remake.
</p>
</main>
"""
        + foot()
    )


def catalogue_js() -> str:
    return """(function () {
  const q = document.getElementById("q");
  const chips = [...document.querySelectorAll(".chip")];
  let year = "all";
  let calOnly = false;
  let workOnly = false;
  let quietOnly = false;

  function apply() {
    const needle = (q.value || "").trim().toLowerCase();
    document.querySelectorAll("table.days tbody tr").forEach((tr) => {
      const y = tr.getAttribute("data-year");
      const cal = tr.getAttribute("data-cal") === "1";
      const work = tr.getAttribute("data-work") === "1";
      const text = tr.getAttribute("data-text") || "";
      let ok = year === "all" || y === year;
      if (calOnly && !cal) ok = false;
      if (workOnly && !work) ok = false;
      if (quietOnly && tr.getAttribute("data-quiet") !== "1") ok = false;
      if (needle && !text.includes(needle)) ok = false;
      tr.classList.toggle("hidden", !ok);
    });
    document.querySelectorAll(".year-head, table.days").forEach((el) => {
      const y = el.getAttribute("data-year");
      const table = document.querySelector("table.days[data-year='" + y + "']");
      const any = table && [...table.querySelectorAll("tbody tr")].some((tr) => !tr.classList.contains("hidden"));
      const showYear = (year === "all" || y === year) && any;
      el.classList.toggle("hidden", !showYear);
    });
  }

  chips.forEach((btn) => {
    btn.addEventListener("click", () => {
      if (btn.dataset.year) {
        year = btn.dataset.year;
        chips.filter((c) => c.dataset.year).forEach((c) =>
          c.setAttribute("aria-pressed", c === btn ? "true" : "false"));
      } else if (btn.dataset.filter === "cal") {
        calOnly = !calOnly;
        btn.setAttribute("aria-pressed", calOnly ? "true" : "false");
      } else if (btn.dataset.filter === "quiet") {
        quietOnly = !quietOnly;
        btn.setAttribute("aria-pressed", quietOnly ? "true" : "false");
      } else if (btn.dataset.filter === "work") {
        workOnly = !workOnly;
        btn.setAttribute("aria-pressed", workOnly ? "true" : "false");
      }
      apply();
    });
  });
  q.addEventListener("input", apply);
})();
"""


def prune_media() -> None:
    """Delete figures under SITE/media that no built page uses, so replaced figures never come
    back with a later build (28 Dec 2026: 70 old figures returned from the tracked site copy)."""
    used = set()
    for p in SITE.rglob("*"):
        if p.is_file() and p.suffix in (".html", ".js", ".css", ".json"):
            used.update(m.split("?")[0].split("#")[0]
                        for m in re.findall(r'media/[^"\'\s)>\\]+', p.read_text(errors="ignore")))
    gone = [p for p in (SITE / "media").rglob("*") if p.is_file() and str(p.relative_to(SITE)) not in used]
    for p in gone:
        p.unlink()
    if gone:
        print(f"removed {len(gone)} unused figures from {SITE / 'media'}")


def main() -> None:
    days = load_days()
    recs = load_pointing()
    apply_pointing(FIG4_EVENT, recs)
    for d in days:
        apply_pointing(d, recs)
    SITE.mkdir(parents=True, exist_ok=True)
    media = copy_media()
    write(SITE / ".nojekyll", "")
    about = SITE / "about.html"
    if about.exists():
        about.unlink()
    write(SITE / "js/catalogue.js", catalogue_js())
    write(SITE / "index.html", index_page(days, media))
    write(SITE / "images.html", images_page(media, days))
    write(SITE / "runs.html", runs_page())
    write(
        SITE / "compare.html",
        '<!DOCTYPE html><meta http-equiv="refresh" content="0; url=images.html">',
    )
    noon = next((d for d in days if d["obsid"] == FIG4_NOON), None)
    write(SITE / "o" / f"{FIG4_OBSID}.html", fig4_page(media, noon))
    for i, d in enumerate(days):
        prev, nxt = neighbours(days, i)
        write(SITE / "o" / f'{d["obsid"]}.html', day_page(d, prev, nxt, media))
    print(f"wrote {len(days) + 1} observation pages under {SITE}")
    # Deep dives and their links on the observation pages, as the last build step (29 Dec 2026:
    # the day-page rebuild a40621c had dropped every deep-dive link). Before prune_media, so the
    # deep-dive figures count as used.
    import deepdive_site
    deepdive_site.main(SITE)
    prune_media()


if __name__ == "__main__":
    main()
