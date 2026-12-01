#!/bin/bash
# Cen A imaged with the model-based CASA bandpass (cal_model), 1 and 4 Dec 2015 x four bands.
#SBATCH --job-name=cm-cena
#SBATCH --partition=cpu-daily
#SBATCH --time=03:00:00
#SBATCH -n1 -c4 --mem=16G
#SBATCH --array=0-7
#SBATCH --output=/home2/andre_csillaghy/mwa/logs/%x_%A_%a.log
set -euo pipefail
source "$HOME/paircars/env.sh"
PAIRS=(84-85 125-126 169-170 187-188)
SUNS=(1132976944 1133236216)
CALS=(1132966928 1133236576)
DAYS=(20151201 20151204)
i=${SLURM_ARRAY_TASK_ID}
export SUN_OBS=${SUNS[$((i / 4))]} CAL_OBS=${CALS[$((i / 4))]} DAY=${DAYS[$((i / 4))]} SOLVER=casa VARIANT=model
python "$HOME/mwa/cena_model/cena_selfcheck.py" "${PAIRS[$((i % 4))]}"
