#!/bin/bash
# 4 Dec 2015: CASA SuperUniform 0.5 s frames from CORRECTED_DATA, two variants x four bands.
# START/STOP select frames (default: a 6-frame test at mid-scan).
#   sbatch -M calc-cpu --export=ALL,START=0,STOP=580 ~/mwa/dec4/dec4-frames.sbatch
#SBATCH --job-name=d4-fr
#SBATCH --partition=cpu-daily
#SBATCH --time=23:59:00
#SBATCH -n1 -c8 --mem=48G
#SBATCH --array=0-7
#SBATCH --output=/home2/andre_csillaghy/mwa/logs/%x_%A_%a.log
set -euo pipefail
source "$HOME/paircars/env.sh"
BANDS=("108 84-85" "162 125-126" "217 169-170" "240 187-188")
VARIANTS=(raw shift)
i=${SLURM_ARRAY_TASK_ID}
VARIANT=${VARIANTS[$((i / 4))]}
read -r LABEL PAIR <<< "${BANDS[$((i % 4))]}"
Q=/scratch/$USER/mwa/quiet_noon
MS=$Q/1133236216/cal_$VARIANT/1133236216_ch${PAIR}_0p5s.ms
OUT=$Q/1133236216/casa_su_$VARIANT
mkdir -p "$OUT/tmp-$LABEL"
export TMPDIR="$OUT/tmp-$LABEL" TMP="$OUT/tmp-$LABEL" TEMP="$OUT/tmp-$LABEL" OPENBLAS_NUM_THREADS=1
export PYTHONPATH="$HOME/mwa/sharma2020"
cd "$OUT"
echo "node=$(hostname) variant=$VARIANT label=$LABEL pair=$PAIR"
python "$HOME/mwa/sharma2020/quiet_noon_casa_snap.py" "$MS" "$OUT/${LABEL}MHz" \
  --metafits "$Q/1133236216/1133236216.metafits" --all-frames \
  --start "${START:-286}" --stop "${STOP:-292}" --int-s 0.5 --datacolumn corrected
echo "DEC4_FRAMES_OK $VARIANT $LABEL"
