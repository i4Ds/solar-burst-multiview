"""Gallery day page generated from the quiet-Sun controller's products (data/qs/<obsid>).

Used by scripts/quiet_sun_site.py: when data/qs/<obsid>/metrics.json exists the
day page is built here, the same way for every observation, in the 1 December
order:

  heading, facts
  CASA, P-AIRCARS and Rapthor, with AIA 193 Å   (compare.png, caption from compare.json)
  CASA / P-AIRCARS / Rapthor                     (each column's map, caption from metrics.json)
  Calibrator                                     (calibrator imaged with each column's solutions)
  pointing (added by the caller)
  Steps                                          (every step figure, with its lede)

Captions state facts from the metrics only; bands below the recipe's quality
thresholds are labelled with the measured reason. No obsid appears in this code.
"""
from __future__ import annotations

import html
import json
import shutil
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DATA = REPO / "data" / "qs"


def _e(s) -> str:
    return html.escape(str(s))


def _fmt(v, nd=2):
    return "–" if v is None else f"{v:.{nd}f}"


def available(obsid: str) -> bool:
    return (DATA / obsid / "metrics.json").exists() and (DATA / obsid / "figs" / "index.json").exists()


def copy_media(media_dir: Path) -> dict[str, str]:
    out = {}
    if not DATA.exists():
        return out
    for d in DATA.iterdir():
        if not available(d.name):
            continue
        dest = media_dir / "qs" / d.name
        dest.mkdir(parents=True, exist_ok=True)
        for png in list((d / "figs").glob("*.png")) + list(d.glob("compare.png")):
            shutil.copy2(png, dest / png.name)
            out[f"qs/{d.name}/{png.name}"] = f"media/qs/{d.name}/{png.name}"
    return out


def _fig(media, key, alt, caption, prefix):
    src = media.get(key)
    if not src:
        return ""
    return (f'<div class="figure"><img src="{prefix}{src}" alt="{_e(alt)}"></div>\n'
            f'<p class="caption">{caption}</p>\n')


def _pairs(m, col):
    return sorted(m.get(col, {}), key=lambda p: int(str(p).split("-")[0]))


def body(d: dict, head_block: str, media: dict[str, str], pointing_html: str, prefix: str = "../") -> str | None:
    o = d["obsid"]
    if not available(o):
        return None
    base = DATA / o
    m = json.loads((base / "metrics.json").read_text())
    idx = json.loads((base / "figs" / "index.json").read_text())["figures"]
    figs = {e["file"]: e for e in idx if not e.get("error")}
    cmp_ = json.loads((base / "compare.json").read_text()) if (base / "compare.json").exists() else {}
    out = [head_block]

    # comparison
    if cmp_:
        rows = []
        for p, v in cmp_["peaks"].items():
            parts = [f"{c} {v[c]:.2f}" for c in ("CASA", "P-AIRCARS", "Rapthor") if c in v]
            rows.append(f"{v['mhz']:.0f} MHz: " + ", ".join(parts) + " MK")
        ratios = [f"{v['mhz']:.0f} MHz {v['CASA/P-AIRCARS']:.2f}" for v in cmp_["peaks"].values() if "CASA/P-AIRCARS" in v]
        cap = ("Rows: coarse-channel pairs. Columns: CASA (Mohan &amp; Oberoi 2017 mean, rotated to solar north), "
               "P-AIRCARS (self-calibrated, one map over the scan), Rapthor (last self-calibration round, first "
               "channel of the pair), AIA 193 Å with the 50 % (dashed) and 80 % radio contours. Each radio panel "
               "has its own colour scale. Peaks: " + "; ".join(rows) + ".")
        if ratios:
            cap += " CASA / P-AIRCARS peak ratio: " + ", ".join(ratios) + "."
        out.append('<h2 class="section">CASA, P-AIRCARS and Rapthor, with AIA 193 Å</h2>\n')
        out.append(_fig(media, f"qs/{o}/compare.png", f"{d['heading']}, three pipelines and AIA 193 Å", cap, prefix))

    # CASA
    casa = m.get("casa", {})
    if any("peak_mk" in v for v in casa.values()):
        bits, poor = [], []
        for p in _pairs(m, "casa"):
            v = casa[p]
            if "peak_mk" not in v:
                continue
            bits.append(f"{v['mhz']:.0f} MHz: peak {v['peak_mk']:.2f} MK, S☉ {v['s_odot_sfu']:.2f} sfu, "
                        f"{v['frames_kept']} of {v['frames_total']} frames kept")
            if v.get("poor"):
                poor.append(f"{v['mhz']:.0f} MHz ({'; '.join(v['poor'])})")
        cap = (f"CASA, phase-only bandpass from {_e(d.get('cal_name') or '')} {_e(d.get('cal_obsid') or '')}, "
               "SuperUniform 0.5 s frames, Haslam 1982 at this pointing. " + "; ".join(bits) + ".")
        if poor:
            cap += " Below the recipe's quality limits: " + "; ".join(poor) + "."
        out.append('<h2 class="section">CASA</h2>\n')
        out.append(_fig(media, f"qs/{o}/13_casa_mean.png", "CASA mean T_B", cap, prefix))

    # P-AIRCARS
    pc = m.get("paircars", {})
    if pc:
        bits = []
        for p in _pairs(m, "paircars"):
            v = pc[p].get("self", {})
            if v.get("peak_mk") is not None:
                bits.append(f"{v['mhz']:.1f} MHz {v['peak_mk']:.2f} MK (beam {v['beam_arcsec'][0]:.0f}″ × "
                            f"{v['beam_arcsec'][1]:.0f}″)")
        failed = [p for p in _pairs(m, "paircars") if "Successful" not in pc[p].get("self", {}).get("result", "")]
        cap = "P-AIRCARS, Stokes I, Briggs 0, one map over the interior scan, Rayleigh–Jeans. Peaks " + "; ".join(bits) + "."
        if failed:
            cap += f" No map for pairs {', '.join(failed)}."
        out.append('<h2 class="section">P-AIRCARS</h2>\n')
        out.append(_fig(media, f"qs/{o}/24_pc_self.png", "P-AIRCARS maps", cap, prefix))

    # Rapthor
    if f"30_rapthor.png" in figs:
        out.append('<h2 class="section">Rapthor</h2>\n')
        out.append(_fig(media, f"qs/{o}/30_rapthor.png", "Rapthor rounds", figs["30_rapthor.png"]["lede"], prefix))

    # calibrator
    sc = m.get("selfcheck", {})
    if sc:
        out.append('<h2 class="section">Calibrator</h2>\n')
        dt = d.get("dt_cal")
        out.append(f'<p class="note">Calibrator {_e(d.get("cal_name") or "")} {_e(d.get("cal_obsid") or "")}'
                   + (f", {abs(float(dt)):.1f} h {'before' if float(dt) < 0 else 'after'} the Sun scan" if dt not in (None, "") else "")
                   + ".</p>\n")
        for f, solver in (("11_casa_selfcheck.png", "casa"), ("21_pc_selfcheck.png", "paircars")):
            if f in figs:
                pk = [f"{p}: {sc[p][solver]['peak_over_rms']:.0f}" for p in sorted(sc) if solver in sc[p]
                      and sc[p][solver].get("peak_over_rms")]
                out.append(_fig(media, f"qs/{o}/{f}", figs[f]["step"], figs[f]["lede"]
                                + (" Peak/rms " + ", ".join(pk) + "." if pk else ""), prefix))

    out.append(pointing_html)

    # steps
    steps = [e for e in idx if not e.get("error")]
    if steps:
        out.append('<h2 class="section">Steps</h2>\n')
        for e in steps:
            out.append(f'<h3>{_e(e["column"])}: {_e(e["step"])}</h3>\n')
            out.append(_fig(media, f"qs/{o}/{e['file']}", e["step"], _e(e["lede"]), prefix))
    prov = json.loads((base / "provenance.json").read_text()) if (base / "provenance.json").exists() else {}
    commits = sorted({v.get("commit") for v in prov.values() if isinstance(v, dict)} - {None})
    out.append(f'<p class="note">Recipe version {m.get("recipe_version")} ({_e(m.get("recipe_hash"))}); '
               f'code {", ".join(commits)}. Runs on calculon under the quiet-Sun controller.</p>\n')
    return "".join(out)
