"""Test values against frequency, with the limits of configs/qa/limits.yaml.

    python -m solarburst.qa.figure OUT.svg LABEL=DIR [LABEL=DIR ...]

Each DIR holds <tag>/qa.json written by `python -m solarburst.qa run`. One
panel per numeric test (peak brightness temperature, flux over the
quiet-Sun disk, dynamic range, centroid offset, pair flux ratio, leakage,
bandpass step). Green: within the warning limit; yellow band: warning;
red band: failure. One marker style per LABEL.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

plt.rcParams["svg.fonttype"] = "none"   # real text in the SVG

PANELS = [   # test id, title, unit, how the value is read
    ("I01", "Peak brightness temperature", "MK", lambda r: r["value"]),
    ("I02", "Flux within 2 R☉ over the 0.5–1 MK disk", "ratio to the 0.75 MK disk", None),
    ("I03", "Dynamic range", "peak / rms", lambda r: r["value"]),
    ("I07", "Centroid offset from the Sun's centre", "R☉", lambda r: r["value"]),
    ("I05", "Flux ratio of the two channels of a pair", "ratio", lambda r: r["value"]),
    ("I04", "Polarisation leakage, brightest of |Q|, |U|, |V|", "fraction of I", lambda r: r["value"]),
    ("C05", "Calibrator bandpass step", "fraction", lambda r: r["value"]),
]


def mhz(r) -> float | None:
    m = re.search(r"([\d.]+) MHz", r.get("where", "") + " " + r.get("message", ""))
    if m:
        return float(m.group(1))
    m = re.search(r"(?:pair|ch) (\d+)(?:-(\d+))?", r.get("where", ""))
    if m:
        ch = [int(x) for x in m.groups() if x]
        return 1.28 * sum(ch) / len(ch)
    return None


def disk_ratio(r) -> float | None:
    m = re.search(r"disk at 0.5-1 MK: ([\d.]+)-([\d.]+)", r.get("message", ""))
    if not m or not isinstance(r["value"], (int, float)):
        return None
    return r["value"] / ((float(m.group(1)) + float(m.group(2))) / 2)


def load(d: Path) -> list[dict]:
    rows = []
    for f in sorted(d.glob("*/qa.json")):
        rows += json.loads(f.read_text())["results"]
    return rows


def bands(ax, r):
    """Shade the warn and fail regions from the result's 'expected' text."""
    e = r.get("expected", "")
    if m := re.match(r"([\d.]+)–([\d.]+) \(fail outside ([\d.]+)–([\d.]+)\)", e):
        w0, w1, f0, f1 = map(float, m.groups())
        return ("range", w0, w1, f0, f1)
    if m := re.match(r"≤ ([\d.]+) \(fail above ([\d.]+)\)", e):
        return ("max", float(m.group(1)), float(m.group(2)))
    if m := re.match(r"≥ ([\d.]+) \(fail below ([\d.]+)\)", e):
        return ("min", float(m.group(1)), float(m.group(2)))
    return None


def main(argv: list[str] | None = None) -> int:
    a = argv if argv is not None else sys.argv[1:]
    return draw(Path(a[0]), [(x.split("=", 1)[0], Path(x.split("=", 1)[1])) for x in a[1:]])


def draw(out: Path, sets: list[tuple[str, Path]]) -> int:
    data = {lab: load(d) for lab, d in sets}
    used = [p for p in PANELS if any(r["id"] == p[0] and r["status"] not in ("skip",) for rs in data.values()
                                    for r in rs)]
    fig, axes = plt.subplots(len(used), 1, figsize=(8, 2.3 * len(used) + 0.6), sharex=True,
                             constrained_layout=True, squeeze=False)
    marks = ["o", "s", "^", "D"]
    for ax, (tid, title, unit, get) in zip(axes[:, 0], used):
        lim_drawn = set()
        for k, (lab, rs) in enumerate(data.items()):
            pts = [r for r in rs if r["id"] == tid and r["status"] not in ("skip", "error")]
            xs, ys, cs = [], [], []
            for r in pts:
                v = disk_ratio(r) if tid == "I02" else get(r)
                f = mhz(r)
                if v is None or f is None or not isinstance(v, (int, float)):
                    continue
                xs.append(f)
                ys.append(v)
                cs.append({"pass": "#2a9d4b", "warn": "#d8a000", "fail": "#c0392b"}.get(r["status"], "0.5"))
                b = None if tid == "I02" else bands(ax, r)
                if b and (b, f // 100) not in lim_drawn:      # limits are per band of frequency
                    lim_drawn.add((b, f // 100))
            ax.scatter(xs, ys, c=cs, marker=marks[k % 4], s=28, edgecolors="black", linewidths=0.4,
                       label=lab, zorder=3)
        # limit lines (one per frequency band, from the results)
        segs = {}
        for rs in data.values():
            for r in rs:
                if r["id"] == tid and r["status"] not in ("skip", "error") and (f := mhz(r)) and tid != "I02":
                    b = bands(ax, r)
                    if b:
                        segs.setdefault(b, []).append(f)
        for b, fs in segs.items():
            x0, x1 = min(fs) - 3, max(fs) + 3
            if b[0] == "range":
                _, w0, w1, f0, f1 = b
                for y in (w0, w1):
                    ax.hlines(y, x0, x1, color="#d8a000", lw=1, ls="--")
                for y in (f0, f1):
                    ax.hlines(y, x0, x1, color="#c0392b", lw=1)
            else:
                _, w, f = b
                ax.hlines(w, x0, x1, color="#d8a000", lw=1, ls="--")
                ax.hlines(f, x0, x1, color="#c0392b", lw=1)
        if tid == "I02":
            # the test allows the 0.5 MK disk / factor up to the 1 MK disk × factor
            # (factor 1.5 warn, 2.5 fail); in units of the 0.75 MK disk:
            lo, hi = 0.5 / 0.75, 1.0 / 0.75
            for y, c, s in ((lo / 1.5, "#d8a000", "--"), (hi * 1.5, "#d8a000", "--"), (lo / 2.5, "#c0392b", "-"),
                            (hi * 2.5, "#c0392b", "-")):
                ax.axhline(y, color=c, lw=1, ls=s)
            ax.set_yscale("log")
        ax.set_title(f"{tid} {title}", fontsize=9, loc="left")
        ax.set_ylabel(unit, fontsize=8)
        ax.tick_params(labelsize=8)
        ax.grid(alpha=0.3)
    axes[0, 0].legend(fontsize=8, loc="best")
    axes[-1, 0].set_xlabel("Frequency (MHz)")
    fig.suptitle("Test values and limits. Dashed: warning limit; solid: failure limit. "
                 "Marker colour: green pass, yellow warning, red failure.", fontsize=9, x=0.01, ha="left")
    fig.savefig(out)
    if out.parent.name != "qa":   # PNG preview next to the status files, not in the repo
        fig.savefig(out.with_suffix(".png"), dpi=90)
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
