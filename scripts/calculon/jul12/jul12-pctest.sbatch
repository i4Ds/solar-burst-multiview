#!/bin/bash
#SBATCH --job-name=j12-pc
#SBATCH --partition=cpu-daily
#SBATCH --time=01:00:00
#SBATCH -n1 -c4 --mem=16G
#SBATCH --array=0-3
#SBATCH --output=/home2/andre_csillaghy/mwa/logs/%x_%A_%a.log
set -euo pipefail
source "$HOME/paircars/env.sh"
PAIRS=(84-85 125-126 169-170 187-188)
export PYTHONPATH="$HOME/mwa/sharma2020" OPENBLAS_NUM_THREADS=1
T=/scratch/$USER/mwa/quiet_noon/1089174016/phasecentre_test/tmp-$SLURM_ARRAY_TASK_ID; mkdir -p $T; export TMPDIR=$T; cd $T
python "$HOME/mwa/jul12/jul12_phasecentre_test.py" "${PAIRS[$SLURM_ARRAY_TASK_ID]}"
