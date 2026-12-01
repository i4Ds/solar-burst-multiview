#!/bin/bash
# Mohan mean T_B for 8 December 2015 noon (1133581016).
# Haslam 1982 at this pointing, not Oberoi 2017 Table 1.
# Isolated CASA_OUT so 4 December casa_su is not overwritten.
#
#   sbatch -M calc-cpu --export=ALL,SUN_OBS=1133581016 \
#     ~/mwa/sharma2020/quiet-dec8-mean.sbatch
#
#SBATCH --job-name=qd8-mean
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

SUN_OBS="${SUN_OBS:-1133581016}"
SCRATCH="/scratch/$USER/mwa/quiet_noon"
MS="$SCRATCH/cal_0p5s_casa/${SUN_OBS}_ch${PAIR}_0p5s.ms"
FITSDIR="$SCRATCH/${SUN_OBS}/casa_su"
OUTDIR="$SCRATCH/${SUN_OBS}/mean_tb"
CODE="${PAPER_CODE:-$HOME/mwa/sharma2020}"
export PYTHONPATH="$CODE"
HASLAM="$HOME/mwa/data/haslam/lambda_haslam408_nofilt.fits"
TIME=2015-12-08T03:39:07

mkdir -p "$OUTDIR" "$CODE/data/haslam"
if [[ -f "$HASLAM" && ! -f "$CODE/data/haslam/lambda_haslam408_nofilt.fits" ]]; then
  cp -n "$HASLAM" "$CODE/data/haslam/" || true
fi

echo "node=$(hostname) label=$LABEL ms=$MS fits=$FITSDIR"
JSON="$OUTDIR/${LABEL}MHz_flux.json"
python "$CODE/sharma2020_oberoi_flux.py" "$MS" "$JSON" \
  --column DATA --sky haslam --time "$TIME" --haslam "$HASLAM"
S_JY=$(python -c "import json; print(float(json.load(open('$JSON'))['s_odot_sfu'])*1e4)")
echo "S_odot ${LABEL} MHz = ${S_JY} Jy"
python "$CODE/quiet_noon_mean_tb.py" \
  "$FITSDIR/${LABEL}MHz_*.fits" \
  "$OUTDIR/${LABEL}MHz_tb.npz" \
  --s-odot-jy "$S_JY"
echo "QD8_MEAN_OK $LABEL"
