#!/bin/bash
# 4 Dec 2015: Haslam flux at this pointing, then Mohan 5-sigma mean T_B of the
# Cen-A-calibrated CASA frames (VARIANT=raw by default).
#SBATCH --job-name=d4-mn
#SBATCH --partition=cpu-daily
#SBATCH --time=02:00:00
#SBATCH -n1 -c4 --mem=16G
#SBATCH --array=0-3
#SBATCH --output=/home2/andre_csillaghy/mwa/logs/%x_%A_%a.log
set -euo pipefail
source "$HOME/paircars/env.sh"
BANDS=("108 84-85" "162 125-126" "217 169-170" "240 187-188")
read -r LABEL PAIR <<< "${BANDS[$SLURM_ARRAY_TASK_ID]}"
VARIANT=${VARIANT:-raw}
Q=/scratch/$USER/mwa/quiet_noon/1133236216
CODE=$HOME/mwa/sharma2020
export PYTHONPATH=$CODE
OUT=$Q/mean_tb_$VARIANT
mkdir -p "$OUT"
JSON=$OUT/${LABEL}MHz_flux.json
python "$CODE/sharma2020_oberoi_flux.py" "$Q/1133236216_ch${PAIR}.ms" "$JSON" \
  --column DATA --sky haslam --time 2015-12-04T03:52:27 --haslam "$HOME/mwa/data/haslam/lambda_haslam408_nofilt.fits"
S_JY=$(python -c "import json; print(float(json.load(open('$JSON'))['s_odot_sfu'])*1e4)")
echo "S_odot $LABEL MHz = $S_JY Jy"
python "$CODE/quiet_noon_mean_tb.py" "$Q/casa_su_$VARIANT/${LABEL}MHz_*.fits" "$OUT/${LABEL}MHz_tb.npz" --s-odot-jy "$S_JY"
echo "DEC4_MEAN_OK $VARIANT $LABEL"
