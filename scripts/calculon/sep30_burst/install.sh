#!/bin/bash
# Copies the scripts for the 30 Sep 2022 burst-mode run to calculon (own folder on /scratch).
set -euo pipefail
cd "$(dirname "$0")/../../.."
R=/scratch/andre_csillaghy/sep30_burst
ssh calculon "mkdir -p $R/bin $R/logs"
rsync -a scripts/calculon/sep30_burst/run.sbatch scripts/calculon/deepdive/sun_rfi_flag.py \
  scripts/calculon/overnight/{burst_series.sh,paircars_submit.py,make_cube.py,montage.py} calculon:$R/bin/
rsync -a --exclude __pycache__ src/solarburst calculon:$R/bin/
# burst_series.sh: plots and logs in this folder, not ~/overnight
ssh calculon "sed -i 's|^BIN=\$HOME/overnight/bin|BIN=$R/bin|; s|^S=/scratch/\$USER/overnight|S=$R|' $R/bin/burst_series.sh && grep -n '^BIN=\|^S=' $R/bin/burst_series.sh"
