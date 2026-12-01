"""Figure style of the step-by-step pipeline figures (from the P-AIRCARS walkthrough).

Near-white background, dark ink, four accents, bold left-aligned panel titles,
no top/right spines, light grid, and an in-panel caption box (note()).
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

INK = "#0b0b0b"
INK2 = "#52514e"
GRID = "#e4e3df"
C1 = "#2a78d6"   # blue
C2 = "#eb6834"   # orange
C3 = "#1baf7a"   # green
C4 = "#6250d6"   # purple
SURF = "#fcfcfb"

RC = {
    "font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2,
    "ytick.color": INK2, "axes.titlesize": 10, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "figure.facecolor": SURF, "axes.facecolor": SURF, "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
}


def apply() -> None:
    plt.rcParams.update(RC)


def note(ax, text: str, loc: str = "bl") -> None:
    x, y, va = (0.02, 0.02, "bottom") if loc == "bl" else (0.02, 0.98, "top")
    ax.text(x, y, text, transform=ax.transAxes, fontsize=8, color=INK, va=va,
            bbox=dict(fc=SURF, ec="none", alpha=0.88))


def suptitle(fig, text: str) -> None:
    fig.suptitle(text, x=0.01, ha="left", fontsize=11, fontweight="bold", color=INK)


def image_axes(ax) -> None:
    ax.grid(False)
    for s in ("top", "right"):
        ax.spines[s].set_visible(True)


apply()
