#!/bin/bash
# CASA SuperUniform frames for one catalogue Sun already on scratch.
# 10 s ASVO measurement sets, DATA column (no calibrator applycal yet).
#
#   sbatch -M calc-cpu --export=ALL,SUN_OBS=1089174016 \
#     ~/mwa/sharma2020/quiet-catalogue-frames.sbatch
#
#SBATCH --job-name=qcat-fr
#SBATCH --partition=cpu-daily
#SBATCH --time=08:00:00
#SBATCH -n1 -c8 --mem=48G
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

SUN_OBS="${SUN_OBS:?set SUN_OBS}"
INT_S="${INT_S:-10}"
SCRATCH="/scratch/$USER/mwa/quiet_noon"
MS="$SCRATCH/${SUN_OBS}/${SUN_OBS}_ch${PAIR}.ms"
META="$SCRATCH/${SUN_OBS}/${SUN_OBS}.metafits"
OUT="$SCRATCH/${SUN_OBS}/casa_su"
CODE="${PAPER_CODE:-$HOME/mwa/sharma2020}"
export PYTHONPATH="$CODE"
export OPENBLAS_NUM_THREADS=1

mkdir -p "$OUT" "$OUT/tmp-$LABEL"
export TMPDIR="$OUT/tmp-$LABEL" TMP="$TMPDIR" TEMP="$TMPDIR"
cd "$OUT"

echo "node=$(hostname) sun=$SUN_OBS label=$LABEL pair=$PAIR dt=${INT_S}s col=data"
python "$CODE/quiet_noon_casa_snap.py" \
  "$MS" "$OUT/${LABEL}MHz" \
  --metafits "$META" --all-frames --int-s "$INT_S" --datacolumn data
echo "QCAT_FRAMES_OK $SUN_OBS $LABEL"
