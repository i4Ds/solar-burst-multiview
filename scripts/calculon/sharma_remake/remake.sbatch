#!/bin/bash
# Remake of Sharma et al. 2022 residual images (§4.1-4.2) from Rohit's
# calibrated sets: one array task per band and scan (tasks.txt).
#   split Rohit's CORRECTED_DATA -> base.ms DATA; 15 s running-median residual
#   (5σ clip) -> CORRECTED_DATA; CASA tclean per 0.5 s (his clean settings:
#   1024², 50″, superuniform, Hogbom, niter 8000); crop around the Sun -> npz;
#   then delete the set and the FITS frames.
#   sbatch -M calc-cpu --array=1-48%8 ~/mwa/sharma_remake/remake.sbatch
#SBATCH --job-name=sh-remake
#SBATCH --partition=cpu-daily
#SBATCH --time=23:59:00
#SBATCH -n1 -c4 --mem=48G
#SBATCH --output=/home2/andre_csillaghy/mwa/logs/%x_%A_%a.log
set -euo pipefail
source "$HOME/paircars/env.sh"
export PYTHONPATH="$HOME/mwa/weakbursts/src"
export OPENBLAS_NUM_THREADS=1
CODE=$HOME/mwa/weakbursts
R=$HOME/mwa/sharma_remake
read -r BAND CH OBS < <(sed -n "${SLURM_ARRAY_TASK_ID}p" "$R/tasks.txt")
NAME=${OBS}_${CH}
MS=/mnt/nas05/data02/rohit/20151203_MWA/new_ms/$BAND/$NAME.ms
W=/scratch/$USER/mwa/sharma_remake/$NAME
OUT=/scratch/$USER/mwa/sharma_remake/crops/$NAME.npz
mkdir -p "$W" "$(dirname "$OUT")" "$R/status"
export TMPDIR="$W/tmp"; mkdir -p "$TMPDIR"
ST=$R/status/$NAME.txt
echo "$(date -Is) start job=${SLURM_JOB_ID} $BAND $NAME" >> "$ST"
if [ -s "$OUT" ]; then echo "$(date -Is) crop exists" >> "$ST"; exit 0; fi
python3 "$CODE/prep.py" base --work "$W" --ms "$MS"
if [ ! -f "$W/base.ms/.residual_done" ]; then
  python3 -m solarburst.residual "$W/base.ms" --in-column DATA --out-column CORRECTED_DATA --window 15 --clip 5 2>&1 | tail -2 >> "$ST"
  touch "$W/base.ms/.residual_done"
fi
echo "$(date -Is) residual done" >> "$ST"
python3 "$CODE/casa_frames.py" "$W/base.ms" "$W/frames" --start 0 --stop 100000 > "$W/frames.log" 2>&1
echo "$(date -Is) frames $(grep -c FRAME_OK "$W/frames.log") ok, $(grep -c FRAME_SKIP "$W/frames.log") skipped" >> "$ST"
python3 "$R/crop_sun.py" "$W/frames" "$W/base.ms" "$OUT" --half 120 | tail -1 >> "$ST"
if [ -s "$OUT" ]; then rm -rf "$W/base.ms" "$W/frames" "$W/tmp" "$W"/casa-*.log; fi
echo "$(date -Is) done" >> "$ST"
