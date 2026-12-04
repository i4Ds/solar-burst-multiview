#!/bin/bash
# 12 July 2014: Mohan 5-sigma mean T_B of the calibrated frames, per calibrator.
# The Haslam S_odot is computed from the DATA column and does not depend on the
# bandpass (|g| = 1), so it is copied from mean_tb/<band>MHz_flux.json.
#   sbatch -M calc-cpu ~/mwa/jul12/jul12-mean.sbatch
#SBATCH --job-name=j12-mn
#SBATCH --partition=cpu-daily
#SBATCH --time=02:00:00
#SBATCH -n1 -c4 --mem=16G
#SBATCH --array=0-7
#SBATCH --output=/home2/andre_csillaghy/mwa/logs/%x_%A_%a.log
set -euo pipefail
source "$HOME/paircars/env.sh"
LABELS=(108 162 217 240)
TAGS=(3C444 VirA)
SUN=1089174016
i=${SLURM_ARRAY_TASK_ID}
TAG=${TAGS[$((i / 4))]}
LABEL=${LABELS[$((i % 4))]}
Q=/scratch/$USER/mwa/quiet_noon/$SUN
CODE=$HOME/mwa/sharma2020
export PYTHONPATH=$CODE
OUT=$Q/mean_tb_$TAG${SUFFIX:-}
mkdir -p "$OUT"
cp "$Q/mean_tb/${LABEL}MHz_flux.json" "$OUT/"
S_JY=$(python -c "import json; print(float(json.load(open('$OUT/${LABEL}MHz_flux.json'))['s_odot_sfu'])*1e4)")
echo "S_odot $SUN $LABEL MHz = $S_JY Jy"
python "$CODE/quiet_noon_mean_tb.py" "$Q/casa_su_$TAG${SUFFIX:-}/${LABEL}MHz_*.fits" "$OUT/${LABEL}MHz_tb.npz" --s-odot-jy "$S_JY"
echo "J12_MEAN_OK $SUN $TAG $LABEL"
