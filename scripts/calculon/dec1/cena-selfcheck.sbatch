#!/bin/bash
# 1 Dec 2015: Cen A imaged with its own bandpass, CASA and P-AIRCARS solutions x four bands.
#   sbatch -M calc-cpu ~/mwa/dec1/cena-selfcheck.sbatch
#SBATCH --job-name=d1-cena
#SBATCH --partition=cpu-daily
#SBATCH --time=03:00:00
#SBATCH -n1 -c4 --mem=16G
#SBATCH --array=0-7
#SBATCH --output=/home2/andre_csillaghy/mwa/logs/%x_%A_%a.log
set -euo pipefail
source "$HOME/paircars/env.sh"
PAIRS=(84-85 125-126 169-170 187-188)
SOLVERS=(casa paircars)
i=${SLURM_ARRAY_TASK_ID}
export SOLVER=${SOLVERS[$((i / 4))]}
python "$HOME/mwa/dec1/cena_selfcheck.py" "${PAIRS[$((i % 4))]}"
