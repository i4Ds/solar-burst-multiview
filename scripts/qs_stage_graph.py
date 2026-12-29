#!/usr/bin/env python3
"""Stage graph of one quiet-Sun day, coloured by the state the controller left behind.

    python scripts/qs_stage_graph.py OBSID [--out f.svg]      (default data/qs/<obsid>/stage_graph.svg)

Reads only the copies made by scripts/qs_pull.py: data/qs/<obsid>/state/, the
calibrator's data/qs/<cal>/state/, data/qs/<obsid>/activity.json and
data/qs/active_handoff.csv. The stage order and scope (per channel or per day)
come from the pipeline's own stage list (scripts/calculon/qs/columns), so a new
stage appears here without a change. Used by scripts/qs_page.py (Steps section).
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, Rectangle  # noqa: E402

plt.rcParams["svg.fonttype"] = "none"      # real text in the SVG
REPO = Path(__file__).resolve().parents[1]
DATA = REPO / "data" / "qs"
sys.path.insert(0, str(REPO / "scripts" / "calculon"))
from qs.columns import all_stages  # noqa: E402

LATER = "later"      # no marker on a finished day: the stage was added after the day ran
COL = {"ok": "#4caf50", "poor": "#ffb300", "skip": "#bdbdbd", "fail": "#e53935", "running": "#42a5f5",
       "stale": "#8d6e63", LATER: "#f5f5f5", None: "#ffffff"}
LABEL = {"ok": "ok", "poor": "poor (a test failed)", "skip": "skipped (not needed)", "fail": "failed",
         "running": "running", "stale": "stale (older recipe)", LATER: "not in this day's run (added later)",
         None: "waiting"}
TITLE = {"pc_self": "P-AIRCARS\nrun", "pc_xfit": "cross-hand\nphase fit\n(calibrator)",
         "pc_xp": "run again\nwith fitted\nphase", "pc_xsun": "cross-hand\nphase check\non the Sun",
         "pc_xs": "run again\nwith Sun\ncorrection", "pc_check": "calibrator\nimaged", "pc_qa": "tests\n(solarburst.qa)"}


def _state(d: Path, key: str, finished: bool):
    for s in ("ok", "poor", "fail", "skip", "stale"):
        f = d / f"{key}.{s}"
        if f.exists():
            return s, f.read_text()
    if (d / f"{key}.jobid").exists():
        return "running", ""
    return (LATER if finished else None), ""


def _minutes(text: str) -> float | None:
    m = re.search(r"rc \d+ ([\d.]+) min", text)
    return float(m.group(1)) if m else None


def _tries(d: Path, key: str) -> int:
    f = d / f"{key}.attempts"
    try:
        return int(f.read_text().strip() or 1) if f.exists() else 0
    except ValueError:
        return 0


def _channels(obsid: str, sd: Path) -> list[str]:
    dj = DATA / obsid / "derive.json"
    if dj.exists():
        return sorted(json.loads(dj.read_text())["pairs"], key=lambda p: int(p.split("-")[0]))
    keys = {p.name.split("@")[1].split(".")[0] for p in sd.glob("pc_self@*")}
    return sorted(keys, key=lambda p: int(p.split("-")[0]))


def handoff_row(obsid: str) -> dict | None:
    f = DATA / "active_handoff.csv"
    if not f.exists():
        return None
    with open(f) as fh:
        for row in csv.reader(fh):
            if row and row[0] == obsid:
                return {"obsid": row[0], "reasons": row[3] if len(row) > 3 else ""}
    return None


def draw(obsid: str, cal: str | None, out: Path, date: str = "") -> dict:
    """Draw the graph to out (.svg and .png). Returns counts for the page caption."""
    sd = DATA / obsid / "state"
    cd = DATA / cal / "state" if cal else None
    finished = (sd / "cleanup.ok").exists()
    chans = _channels(obsid, sd)
    actf = DATA / obsid / "activity.json"
    act = json.loads(actf.read_text()) if actf.exists() else {}
    hand = handoff_row(obsid)
    counts: dict[str, dict[str, int]] = {}

    fig, ax = plt.subplots(figsize=(19, 9.2))
    ax.set_xlim(0, 19)
    ax.set_ylim(-1.0, 9.2)
    ax.axis("off")
    seen: set = set()

    def box(x, y, w, h, key, d, title, sub="", fin=finished):
        s, txt = _state(d, key, fin) if d else (None, "")
        if key == "download" and s is None and d and _state(d, "extract", False)[0]:
            s, sub = "skip", "\n(on the NAS)"      # data were on the NAS: nothing downloaded
        seen.add(s)
        ax.add_patch(Rectangle((x, y), w, h, fc=COL[s], ec="#333", lw=1, hatch="//" if s == LATER else None))
        m = _minutes(txt)
        n = _tries(d, key) if d else 0
        extra = (f"\n{m:.0f} min" if m and m >= 1 else "") + (f"\n{n} tries" if n > 1 else "")
        ax.text(x + w / 2, y + h / 2, title + sub + extra, ha="center", va="center", fontsize=8)
        counts.setdefault(key, {})[s] = 1
        return s

    def arrow(x0, y0, x1, y1):
        ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=10, color="#555", lw=1))

    # data stages: calibrator above, Sun below (data stages are never "added later")
    ytop, ybot, w, h = 6.9, 4.4, 0.78, 0.9
    for i, k in enumerate(["locate", "download", "extract", "derive"]):
        x = 0.25 + i * 0.95
        if cd:
            box(x, ytop, w, h, k, cd, k, fin=False)
        box(x, ybot, w, h, k, sd, k, fin=False)
        if i:
            if cd:
                arrow(x - 0.17, ytop + h / 2, x, ytop + h / 2)
            arrow(x - 0.17, ybot + h / 2, x, ybot + h / 2)
    if cd:
        ax.text(0.25, ytop + h + 0.12, f"calibrator {cal}", fontsize=9, weight="bold")
    ax.text(0.25, ybot + h + 0.12, f"Sun {obsid}", fontsize=9, weight="bold")
    xd = 0.25 + 3 * 0.95 + w

    # processing stages, in the order of the pipeline's stage list
    x, y0 = 4.35, 0.3
    cell_h = 8.2 / max(len(chans), 1)
    prev_right = xd
    for st in all_stages():
        if st.scope in ("pair", "chan"):
            cw = 0.95
            c = counts.setdefault(st.name, {})
            for j, p in enumerate(chans):
                yy = y0 + (len(chans) - 1 - j) * cell_h
                key = f"{st.name}@{p}"
                s, txt = _state(sd, key, finished)
                seen.add(s)
                ck = "skip_up" if s == "skip" and "upstream" in txt else s
                c[ck] = c.get(ck, 0) + 1
                ax.add_patch(Rectangle((x, yy), cw, cell_h * 0.9, fc=COL[s], ec="#333", lw=0.5,
                                       hatch="//" if s == LATER else None))
                m, n = _minutes(txt), _tries(sd, key)
                lab = (f"{m:.0f}" if m and m >= 1 else "") + (f" ×{n}" if n > 1 else "")
                if s == "skip":
                    lab = "upstream failed" if "upstream" in txt else "not needed"
                fx = sd / f"{key}.fixes.json"
                if st.name == "pc_qa" and fx.exists():
                    nf = len(json.loads(fx.read_text()).get("tests", []))
                    lab = f"{nf} failed" if nf else lab
                ax.text(x + cw / 2, yy + cell_h * 0.45, lab, ha="center", va="center", fontsize=6.5)
                if prev_right == xd:
                    ax.text(x - 0.05, yy + cell_h * 0.45, f"ch {p}", ha="right", va="center", fontsize=6.5)
            ax.text(x + cw / 2, y0 + len(chans) * cell_h + 0.08, TITLE.get(st.name, st.name),
                    ha="center", va="bottom", fontsize=8)
        else:
            cw = 0.85
            box(x, 3.2, cw, 2.2, st.name, sd, TITLE.get(st.name, st.name))
        if prev_right == xd:     # both derives feed the first per-channel stage
            if cd:
                arrow(xd + 0.02, ytop + h / 2, x - 0.5, 4.45)
            arrow(xd + 0.02, ybot + h / 2, x - 0.5, 4.3)
        else:
            arrow(prev_right + 0.02, 4.3, x - 0.02, 4.3)
        prev_right = x + cw
        x = prev_right + 0.38

    box(x, 3.2, 0.85, 2.2, "figs", sd, "figures", fin=False)
    arrow(prev_right + 0.02, 4.3, x - 0.02, 4.3)
    x2 = x + 0.85 + 0.38
    verdict = act.get("verdict") if finished else None     # measured by the clean-up job
    box(x2, 3.2, 1.25, 2.2, "cleanup", sd, "clean-up",
        f"\n+ activity:\n{verdict}" if verdict else "\n+ activity\n(measured at\nclean-up)", fin=False)
    arrow(x + 0.85 + 0.02, 4.3, x2 - 0.02, 4.3)
    if verdict and act.get("reasons"):
        ax.text(x2, 2.95, "\n".join(act["reasons"]), fontsize=7.5, va="top")
    x3 = x2 + 1.25 + 0.38
    ax.add_patch(Rectangle((x3, 3.2), 1.45, 2.2, fc="#ce93d8" if hand else "#ffffff", ec="#333", lw=1))
    ax.text(x3 + 0.72, 4.3, "hand-off list\n(each tick)\n\n" + ("in active_handoff.csv\n→ bursts\npipeline"
                                                               if hand else "not on the list"),
            ha="center", va="center", fontsize=8)
    arrow(x2 + 1.25 + 0.02, 4.3, x3 - 0.02, 4.3)

    lx = 0.25
    for s in [k for k in COL if k in seen]:
        ax.add_patch(Rectangle((lx, -0.75), 0.3, 0.3, fc=COL[s], ec="#333", lw=0.7,
                               hatch="//" if s == LATER else None))
        ax.text(lx + 0.38, -0.6, LABEL[s], va="center", fontsize=8)
        lx += 0.55 + 0.075 * len(LABEL[s])
    ax.text(lx + 0.2, -0.6, "numbers in cells: run time in minutes; ×n: tries (retry by the fix library); "
            "tests: number of failed tests", va="center", fontsize=8)
    ax.text(0.25, 2.6, "One cell per coarse\nchannel (or pair),\nlowest at the top.\n"
            "Read from the state\nfiles the controller\nwrote.", fontsize=8, va="top", color="#444")
    # newest state change; recipe_version is rewritten by every tick, so it does not count
    pulled = max((p.stat().st_mtime for p in sd.glob("*") if p.name != "recipe_version"), default=time.time())
    ax.set_title(f"Quiet-Sun pipeline, {date} (obsid {obsid}): every stage and its state, as of "
                 f"{time.strftime('%d %b %Y %H:%M', time.localtime(pulled))} (latest state change). "
                 f"Made {time.strftime('%d %b %Y')}.", fontsize=11)
    fig.tight_layout()
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out)
    fig.savefig(out.with_suffix(".png"), dpi=60)    # thumbnail for lists
    plt.close(fig)
    return {"channels": len(chans), "finished": finished, "counts": counts, "verdict": verdict,
            "reasons": (act.get("reasons") or []) if verdict else [], "handoff": bool(hand)}


def caption(info: dict) -> str:
    """Facts only, from the states."""
    c, n = info["counts"], info["channels"]
    parts = [f"{n} channels" if n else "no channels yet"]

    def k(stage, state):
        return c.get(stage, {}).get(state, 0)
    if k("pc_qa", "poor") or k("pc_qa", "ok"):
        parts.append(f"tests passed in {k('pc_qa', 'ok')}, poor in {k('pc_qa', 'poor')}")
    if k("pc_xs", "ok") or k("pc_xs", "skip"):
        parts.append(f"run again with the Sun correction in {k('pc_xs', 'ok')}, not needed in {k('pc_xs', 'skip')}")
    if k("pc_xs", LATER):
        parts.append("the Sun phase check was added after this day ran")
    fails = sum(v.get("fail", 0) for v in c.values())
    if fails:
        parts.append(f"{fails} failed job{'s' * (fails > 1)}")
    up = max((v.get("skip_up", 0) for v in c.values()), default=0)
    if up:
        parts.append(f"{up} channel{'s' * (up > 1)} stopped after a failed run")
    if info["verdict"]:
        parts.append(f"activity: {info['verdict']}" + (f" ({', '.join(info['reasons'])})" if info["reasons"] else ""))
    if info["handoff"]:
        parts.append("on the hand-off list for the active-Sun pipeline")
    if not info["finished"]:
        parts.append("still being processed")
    return "Every stage of the day and its state. " + "; ".join(parts) + "."


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("obsid")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    from qs.common import load_catalogue
    day = next(d for d in load_catalogue() if d.obsid == a.obsid)
    out = a.out or DATA / a.obsid / "stage_graph.svg"
    info = draw(a.obsid, day.cal, out, str(day.date))
    print(out)
    print(caption(info))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
