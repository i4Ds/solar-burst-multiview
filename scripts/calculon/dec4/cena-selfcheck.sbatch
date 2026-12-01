#!/bin/bash
# 4 Dec 2015: Cen A imaged with its own bandpass: CASA raw, CASA shift, P-AIRCARS x four bands.
#   sbatch -M calc-cpu ~/mwa/dec4/cena-selfcheck.sbatch
#SBATCH --job-name=d4-cena
#SBATCH --partition=cpu-daily
#SBATCH --time=03:00:00
#SBATCH -n1 -c4 --mem=16G
#SBATCH --array=0-11
#SBATCH --output=/home2/andre_csillaghy/mwa/logs/%x_%A_%a.log
set -euo pipefail
source "$HOME/paircars/env.sh"
PAIRS=(84-85 125-126 169-170 187-188)
SOLVERS=(casa casa paircars)
VARIANTS=(raw shift raw)
i=${SLURM_ARRAY_TASK_ID}
export SOLVER=${SOLVERS[$((i / 4))]} VARIANT=${VARIANTS[$((i / 4))]}
python "$HOME/mwa/dec4/cena_selfcheck.py" "${PAIRS[$((i % 4))]}"
