#!/bin/bash
# Oberoi S_odot (table1 sky) then Mohan mean T_B for 4 December 2015 frames.
#
#   sbatch -M calc-cpu ~/mwa/sharma2020/quiet-noon-mean.sbatch
#
#SBATCH --job-name=qn-mean
#SBATCH --partition=cpu-daily
#SBATCH --time=04:00:00
#SBATCH -n1 -c4 --mem=16G
#SBATCH --array=0-3
#SBATCH --output=/home2/andre_csillaghy/mwa/logs/%x_%A_%a.log
#SBATCH --mail-type=END,FAIL
#SBATCH --mail-user=andre.csillaghy@fhnw.ch

set -euo pipefail
source "$HOME/paircars/env.sh"

BANDS=(
  "108 84-85"
  "162 125-126"
  "217 169-170"
  "240 187-188"
)
idx="${SLURM_ARRAY_TASK_ID:-0}"
read -r LABEL PAIR <<< "${BANDS[$idx]}"

SUN_OBS="${SUN_OBS:-1133236216}"
SCRATCH="/scratch/$USER/mwa/quiet_noon"
MS="$SCRATCH/cal_0p5s_casa/${SUN_OBS}_ch${PAIR}_0p5s.ms"
FITSDIR="$SCRATCH/casa_su"
OUTDIR="$SCRATCH/mean_tb"
CODE="${PAPER_CODE:-$HOME/mwa/sharma2020}"
export PYTHONPATH="$CODE"

mkdir -p "$OUTDIR"
JSON="$OUTDIR/${LABEL}MHz_flux.json"
python "$CODE/sharma2020_oberoi_flux.py" "$MS" "$JSON" --column DATA --sky table1
S_JY=$(python -c "import json; print(float(json.load(open('$JSON'))['s_odot_sfu'])*1e4)")
echo "S_odot ${LABEL} MHz = ${S_JY} Jy"
python "$CODE/quiet_noon_mean_tb.py" \
  "$FITSDIR/${LABEL}MHz_*.fits" \
  "$OUTDIR/${LABEL}MHz_tb.npz" \
  --s-odot-jy "$S_JY"
echo "QN_MEAN_OK $LABEL"
