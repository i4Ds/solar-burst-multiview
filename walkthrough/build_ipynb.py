#!/usr/bin/env python3
"""paircars_walkthrough.py (percent format: '# %%' code cells, '# %% [markdown]' text cells) -> .ipynb.
Edit the .py; rebuild with  python build_ipynb.py"""
import json, re, sys
src = sys.argv[1] if len(sys.argv) > 1 else "paircars_walkthrough.py"
out = src.replace(".py", ".ipynb")
cells, kind, buf = [], None, []
def flush():
    if kind is None:
        return
    text = "\n".join(buf).strip("\n")
    if kind == "markdown":
        text = "\n".join(re.sub(r"^# ?", "", l) for l in text.splitlines())
        cells.append({"cell_type": "markdown", "metadata": {}, "source": text.splitlines(True)})
    else:
        cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": text.splitlines(True)})
for line in open(src).read().splitlines():
    if line.startswith("# %%"):
        flush(); kind = "markdown" if "[markdown]" in line else "code"; buf = []
    else:
        buf.append(line)
flush()
nb = {"cells": cells, "nbformat": 4, "nbformat_minor": 5,
      "metadata": {"kernelspec": {"name": "paircars_nb", "display_name": "P-AIRCARS walkthrough (paircars_nb)", "language": "python"},
                   "language_info": {"name": "python"}}}
json.dump(nb, open(out, "w"), indent=1)
print(out, len(cells), "cells")
