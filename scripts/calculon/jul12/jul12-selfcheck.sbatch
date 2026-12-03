#!/bin/bash
# 12 July 2014: each calibrator imaged with its own bandpass (cena_model/cena_selfcheck.py,
# SOLVER=casa, VARIANT=<TAG> so the caltable is $Q/1089174016/cal_<TAG>/), phase centre
# on the calibrator. Array: 0-3 3C444 x four bands, 4-7 Vir A.
#   sbatch -M calc-cpu ~/mwa/jul12/jul12-selfcheck.sbatch
#SBATCH --job-name=j12-sc
#SBATCH --partition=cpu-daily
#SBATCH --time=03:00:00
#SBATCH -n1 -c4 --mem=16G
#SBATCH --array=0-7
#SBATCH --output=/home2/andre_csillaghy/mwa/logs/%x_%A_%a.log
set -euo pipefail
source "$HOME/paircars/env.sh"
PAIRS=(84-85 125-126 169-170 187-188)
CALS=(1089154616 1089193288)
TAGS=(3C444 VirA)
POS=("J2000 22h14m25.75s -17d01m36.3s" "J2000 12h30m49.42s +12d23m28.0s")
i=${SLURM_ARRAY_TASK_ID}
k=$((i / 4))
export SUN_OBS=1089174016 CAL_OBS=${CALS[$k]} SOLVER=casa VARIANT=${TAGS[$k]} CAL_POS="${POS[$k]}"
cd "$HOME/mwa/cena_model"
python - "${PAIRS[$((i % 4))]}" <<'PY'
import os, sys
sys.argv = ["cena_selfcheck.py", sys.argv[1]]
import cena_selfcheck as sc
sc.NGC5128 = os.environ["CAL_POS"]   # phase centre on this calibrator
raise SystemExit(sc.main())
PY
