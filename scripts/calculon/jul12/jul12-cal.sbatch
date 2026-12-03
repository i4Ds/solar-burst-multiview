#!/bin/bash
# 12 July 2014: phase-only CASA bandpass (P-AIRCARS sky model) from 3C444 and from Vir A,
# each applied to the 10 s Sun 1089174016. Array: 0-3 3C444 x four bands, 4-7 Vir A.
#   sbatch -M calc-cpu ~/mwa/jul12/jul12-cal.sbatch
#SBATCH --job-name=j12-bp
#SBATCH --partition=cpu-daily
#SBATCH --time=03:00:00
#SBATCH -n1 -c8 --mem=48G
#SBATCH --array=0-7
#SBATCH --output=/home2/andre_csillaghy/mwa/logs/%x_%A_%a.log
set -euo pipefail
source "$HOME/paircars/env.sh"
PAIRS=(84-85 125-126 169-170 187-188)
CALS=(1089154616 1089193288)
TAGS=(3C444 VirA)
i=${SLURM_ARRAY_TASK_ID}
export SUN_OBS=1089174016 CAL_OBS=${CALS[$((i / 4))]} TAG=${TAGS[$((i / 4))]}
python "$HOME/mwa/jul12/jul12_cal.py" "${PAIRS[$((i % 4))]}"
