"""Run a walkthrough notebook source (.py, "# %%" cells) without Jupyter, as a batch job.

    python run_py_cells.py paircars_walkthrough_jul12.py <figure dir>

Executes the code cells in order in one namespace (lines starting with % are IPython magics and
are skipped). After each cell, every open matplotlib figure is saved as <section>_<n>.png and .svg
in the figure directory, named after the last section heading above the cell (B3.4 -> B3_4_1.png),
and closed. Prints one line per cell; the last line is PY_CELLS_OK. A failing cell stops the run
with its traceback (the figures of the cells before it are kept).
"""
import os
import re
import sys
import time
import traceback

os.environ.setdefault("MPLBACKEND", "Agg")
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

src, figdir = sys.argv[1], sys.argv[2]
os.makedirs(figdir, exist_ok=True)
cells, cur = [], None
for line in open(src).read().splitlines():
    if line.startswith("# %%"):
        cur = {"md": "[markdown]" in line, "lines": []}
        cells.append(cur)
    elif cur is not None:
        cur["lines"].append(line)

ns = {"__name__": "__main__"}
section, count = "A0", {}
for i, c in enumerate(cells):
    if c["md"]:
        for l in c["lines"]:
            m = re.match(r"#\s*#{2,3}\s*(B\d+(?:\.\d+)?)", l)
            if m:
                section = m.group(1).replace(".", "_")
        continue
    code = "\n".join(l for l in c["lines"] if not l.lstrip().startswith("%"))
    first = next((l for l in c["lines"] if l.strip()), "")[:70]
    t0 = time.time()
    try:
        exec(compile(code, f"{os.path.basename(src)}:cell{i}", "exec"), ns)
    except Exception:
        print(f"cell {i} [{section}] FAILED after {time.time() - t0:.0f} s: {first}", flush=True)
        traceback.print_exc()
        sys.exit(1)
    saved = []
    for num in plt.get_fignums():
        count[section] = count.get(section, 0) + 1
        stem = f"{figdir}/{section}_{count[section]}"
        fig = plt.figure(num)
        fig.savefig(stem + ".png", dpi=110, bbox_inches="tight")
        fig.savefig(stem + ".svg", bbox_inches="tight")
        saved.append(os.path.basename(stem))
    plt.close("all")
    print(f"cell {i} [{section}] ok ({time.time() - t0:.0f} s): {first}" + (f"  figures: {', '.join(saved)}" if saved else ""), flush=True)
print("PY_CELLS_OK")
