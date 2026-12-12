#!/usr/bin/env bash
# Mac only: QuartiCal 0.2.6 (the version in P-AIRCARS's udocker image) in its own conda env `quartical`
# inside the Colima container. Python in the udocker image crashes on the Mac, so the notebook runs
# QuartiCal from this env instead (walkthrough/wt.py, mac_direct_tools).
# astLib 0.11.10 (needed through astro-tigger-lsm) only builds with setuptools 60-69 and no build isolation.
set -euo pipefail
docker --context colima-paircars exec -u paircars paircars bash -lc '
source /opt/miniforge3/etc/profile.d/conda.sh
conda env list | grep -q "^quartical " || conda create -q -y -n quartical python=3.10
conda activate quartical
pip install -q "setuptools>=60,<70" wheel "numpy<2"
pip install -q --no-build-isolation "astlib==0.11.10"
pip install -q quartical==0.2.6
goquartical --help >/dev/null 2>&1 || true
command -v goquartical && echo QUARTICAL_OK'
