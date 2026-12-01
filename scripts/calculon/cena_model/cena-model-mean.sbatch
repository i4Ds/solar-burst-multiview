#!/bin/bash
# Mohan 5-sigma mean T_B of the model-bandpass CASA frames. The Haslam S_odot does
# not depend on the bandpass, so it is read from mean_tb_raw/<band>MHz_flux.json.
#SBATCH --job-name=cm-mn
#SBATCH --partition=cpu-daily
#SBATCH --time=02:00:00
#SBATCH -n1 -c4 --mem=16G
#SBATCH --array=0-7
#SBATCH --output=/home2/andre_csillaghy/mwa/logs/%x_%A_%a.log
set -euo pipefail
source "$HOME/paircars/env.sh"
LABELS=(108 162 217 240)
SUNS=(1132976944 1133236216)
i=${SLURM_ARRAY_TASK_ID}
SUN=${SUNS[$((i / 4))]}
LABEL=${LABELS[$((i % 4))]}
Q=/scratch/$USER/mwa/quiet_noon/$SUN
CODE=$HOME/mwa/sharma2020
export PYTHONPATH=$CODE
OUT=$Q/mean_tb_model
mkdir -p "$OUT"
cp "$Q/mean_tb_raw/${LABEL}MHz_flux.json" "$OUT/"
S_JY=$(python -c "import json; print(float(json.load(open('$OUT/${LABEL}MHz_flux.json'))['s_odot_sfu'])*1e4)")
echo "S_odot $SUN $LABEL MHz = $S_JY Jy"
python "$CODE/quiet_noon_mean_tb.py" "$Q/casa_su_model/${LABEL}MHz_*.fits" "$OUT/${LABEL}MHz_tb.npz" --s-odot-jy "$S_JY"
echo "CM_MEAN_OK $SUN $LABEL"
