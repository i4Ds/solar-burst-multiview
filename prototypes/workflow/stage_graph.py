"""Stage graph of one day, coloured by the state the controller left behind.

    python stage_graph.py <state copy> <obsid> <cal obsid> [--handoff "<line of active_handoff.csv>"] [--out f.svg]

<state copy> holds copies of /scratch/.../qs/<obsid>/state/ (as <obsid>/), the
calibrator's state (<cal>/) and <obsid>.activity.json. Read only; nothing on
calculon is changed. The stage order and scope (per pair or per day) come from
the pipeline's own stage list (scripts/calculon/qs/columns), so the drawing
follows the code.

Like Airflow's graph view, without Airflow: no server, one SVG per day.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, Rectangle  # noqa: E402

plt.rcParams["svg.fonttype"] = "none"
REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "calculon"))
from qs.columns import all_stages  # noqa: E402

COL = {"ok": "#4caf50", "poor": "#ffb300", "skip": "#bdbdbd", "fail": "#e53935", "running": "#42a5f5",
       "stale": "#8d6e63", None: "#ffffff"}
LABEL = {"ok": "ok", "poor": "poor (a test failed)", "skip": "skipped (not needed)", "fail": "failed",
         "running": "running", None: "not run"}
TITLE = {"pc_self": "P-AIRCARS\nrun", "pc_xfit": "cross-hand\nphase fit\n(calibrator)",
         "pc_xp": "run again\nwith fitted\nphase", "pc_xsun": "cross-hand\nphase check\non the Sun",
         "pc_xs": "run again\nwith Sun\ncorrection", "pc_check": "calibrator\nimaged", "pc_qa": "tests\n(solarburst.qa)"}


def state(d: Path, key: str):
    for s in ("ok", "poor", "fail", "skip", "running", "stale"):
        f = d / f"{key}.{s}"
        if f.exists():
            return s, f.read_text()
    if (d / f"{key}.jobid").exists():
        return "running", ""
    return None, ""


def minutes(text: str) -> float | None:
    m = re.search(r"rc \d+ ([\d.]+) min", text)
    return float(m.group(1)) if m else None


def tries(d: Path, key: str) -> int:
    f = d / f"{key}.attempts"
    return int(f.read_text().strip() or 1) if f.exists() else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("copy", type=Path)
    ap.add_argument("obsid")
    ap.add_argument("cal")
    ap.add_argument("--handoff", default="")
    ap.add_argument("--date", default="")
    ap.add_argument("--out", type=Path, default=Path("stage_graph.svg"))
    a = ap.parse_args()
    sd, cd = a.copy / a.obsid, a.copy / a.cal
    pairs = sorted({k.split("@")[1].split(".")[0] for k in (p.name for p in sd.glob("pc_self@*"))}, key=int)
    act = json.loads((a.copy / f"{a.obsid}.activity.json").read_text()) \
        if (a.copy / f"{a.obsid}.activity.json").exists() else {}

    fig, ax = plt.subplots(figsize=(19, 9.2))
    ax.set_xlim(0, 19)
    ax.set_ylim(-1.0, 9.2)
    ax.axis("off")
    seen: set = set()
    retried: list[str] = []

    def box(x, y, w, h, key, d, title, sub=""):
        s, txt = state(d, key)
        seen.add(s)
        ax.add_patch(Rectangle((x, y), w, h, fc=COL[s], ec="#333", lw=1))
        m = minutes(txt)
        n = tries(d, key)
        extra = (f"\n{m:.0f} min" if m and m >= 1 else "") + (f"\n{n} tries" if n > 1 else "")
        if n > 1:
            retried.append(key)
        ax.text(x + w / 2, y + h / 2, title + sub + extra, ha="center", va="center", fontsize=8)
        return s

    def arrow(x0, y0, x1, y1):
        ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=10, color="#555", lw=1))

    # data stages: calibrator row above, Sun row below
    data = ["locate", "download", "extract", "derive"]
    ytop, ybot, w, h = 6.9, 4.4, 0.78, 0.9
    for i, k in enumerate(data):
        x = 0.25 + i * 0.95
        box(x, ytop, w, h, k, cd, k)
        box(x, ybot, w, h, k, sd, k)
        if i:
            arrow(x - 0.17, ytop + h / 2, x, ytop + h / 2)
            arrow(x - 0.17, ybot + h / 2, x, ybot + h / 2)
    ax.text(0.25, ytop + h + 0.12, f"calibrator {a.cal}", fontsize=9, weight="bold")
    ax.text(0.25, ybot + h + 0.12, f"Sun {a.obsid}", fontsize=9, weight="bold")
    xd = 0.25 + 3 * 0.95 + w

    # processing stages from the pipeline's stage list
    x = 4.35
    cell_h = 8.2 / len(pairs)
    y0 = 0.3
    prev_right = xd
    for st in all_stages():
        if st.scope == "pair":
            cw = 0.95
            for j, p in enumerate(pairs):
                yy = y0 + (len(pairs) - 1 - j) * cell_h
                s, txt = state(sd, f"{st.name}@{p}")
                seen.add(s)
                ax.add_patch(Rectangle((x, yy), cw, cell_h * 0.9, fc=COL[s], ec="#333", lw=0.5))
                m = minutes(txt)
                n = tries(sd, f"{st.name}@{p}")
                if n > 1:
                    retried.append(f"{st.name}@{p}")
                lab = (f"{m:.0f}" if m and m >= 1 else "") + (f" ×{n}" if n > 1 else "")
                if s == "skip":
                    lab = "not needed"
                fx = sd / f"{st.name}@{p}.fixes.json"
                if st.name == "pc_qa" and fx.exists():
                    nf = len(json.loads(fx.read_text()).get("tests", []))
                    lab = f"{nf} failed" if nf else lab
                ax.text(x + cw / 2, yy + cell_h * 0.45, lab, ha="center", va="center", fontsize=6.5)
                if prev_right == xd:   # channel labels left of the first per-pair column
                    ax.text(x - 0.05, yy + cell_h * 0.45, f"ch {p}", ha="right", va="center", fontsize=6.5)
            ax.text(x + cw / 2, y0 + len(pairs) * cell_h + 0.08, TITLE.get(st.name, st.name),
                    ha="center", va="bottom", fontsize=8)
            right = x + cw
        else:
            cw = 0.85
            box(x, 3.2, cw, 2.2, st.name, sd, TITLE.get(st.name, st.name))
            right = x + cw
        if prev_right == xd:     # both derives feed the first per-pair stage
            arrow(xd + 0.02, ytop + h / 2, x - 0.5, 4.45)
        arrow(prev_right + 0.02, 4.3 if prev_right != xd else ybot + h / 2, x - (0.5 if prev_right == xd else 0.02), 4.3)
        prev_right = right
        x = right + 0.38
    # figures, clean-up with activity, hand-off
    box(x, 3.2, 0.85, 2.2, "figs", sd, "figures")
    arrow(prev_right + 0.02, 4.3, x - 0.02, 4.3)
    x2 = x + 0.85 + 0.38
    verdict = act.get("verdict", "?")
    why = "\n".join(act.get("reasons", []))
    box(x2, 3.2, 1.25, 2.2, "cleanup", sd, "clean-up", f"\n+ activity:\n{verdict}")
    arrow(x + 0.85 + 0.02, 4.3, x2 - 0.02, 4.3)
    x3 = x2 + 1.25 + 0.38
    if a.handoff:
        f = a.handoff.split(",")
        ax.add_patch(Rectangle((x3, 3.2), 1.45, 2.2, fc="#ce93d8", ec="#333", lw=1))
        ax.text(x3 + 0.72, 4.3, f"hand-off list\n(each tick)\n\nin active_handoff.csv\n→ bursts\npipeline",
                ha="center", va="center", fontsize=8)
        arrow(x2 + 1.25 + 0.02, 4.3, x3 - 0.02, 4.3)
    if why:
        ax.text(x2, 2.95, why, fontsize=7.5, va="top")

    # legend and title
    lx = 0.25
    for s in [k for k in COL if k in seen]:
        ax.add_patch(Rectangle((lx, -0.75), 0.3, 0.3, fc=COL[s], ec="#333", lw=0.7))
        ax.text(lx + 0.38, -0.6, LABEL.get(s, s), va="center", fontsize=8)
        lx += 0.55 + 0.075 * len(LABEL.get(s, s))
    ax.text(lx + 0.2, -0.6, "numbers in cells: run time in minutes; ×n: tries (retry by the fix library); "
            "tests: number of failed tests",
            va="center", fontsize=8)
    ax.text(0.25, 2.6, "Per channel: one cell\nper coarse channel,\nlowest at the top.\n"
            "Read from the state\nfiles the controller\nwrote; nothing rerun.", fontsize=8, va="top", color="#444")
    ax.set_title(f"Quiet-Sun pipeline, {a.date} (obsid {a.obsid}): every stage and its state. "
                 f"Stage order from scripts/calculon/qs/columns. Made {time.strftime('%d %b %Y')}.", fontsize=11)
    fig.tight_layout()
    fig.savefig(a.out)
    fig.savefig(a.out.with_suffix(".png"), dpi=110)
    print(a.out, "retried:", retried)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
