#!/bin/bash
# Weak bursts, route B (CASA): base.ms + running-median residual, then frames.
#   sbatch -M calc-cpu ~/mwa/weakbursts/routeB.sbatch            # prep (base + B.ms)
#   sbatch -M calc-cpu --array=0-3 --export=ALL,STEP=image ~/mwa/weakbursts/routeB.sbatch
#   STEP=fixedref, then STEP=fimage (array 0-3): Sharma's fixed-reference subtraction
# Writes only under /scratch/$USER/mwa/weakbursts/1133148288_187-188/.
#SBATCH --job-name=wb-routeB
#SBATCH --partition=cpu-daily
#SBATCH --time=23:59:00
#SBATCH -n1 -c8 --mem=48G
#SBATCH --output=/home2/andre_csillaghy/mwa/logs/%x_%A_%a.log
set -euo pipefail
source "$HOME/paircars/env.sh"
export PYTHONPATH="$HOME/mwa/weakbursts/src"
export OPENBLAS_NUM_THREADS=1
W=/scratch/$USER/mwa/weakbursts/1133148288_187-188
CODE=$HOME/mwa/weakbursts
STEP="${STEP:-prep}"
mkdir -p "$W"; export TMPDIR="$W/tmp"; mkdir -p "$TMPDIR"
STATUS=$CODE/status_routeB.txt
echo "$(date -Is) start $STEP task=${SLURM_ARRAY_TASK_ID:-} job=$SLURM_JOB_ID" >> "$STATUS"
if [ "$STEP" = prep ]; then
  python3 "$CODE/prep.py" base --work "$W"
  python3 "$CODE/prep.py" B --work "$W"
elif [ "$STEP" = fixedref ]; then
  python3 "$CODE/prep.py" F --work "$W"
elif [ "$STEP" = fimage ]; then
  # Rohit's settings for Sharma's residual maps: 1 s, natural, niter 20000.
  i=${SLURM_ARRAY_TASK_ID:-0}; N=${NFRAMES:-296}; PER=$(( (N + 3) / 4 ))
  python3 "$CODE/casa_frames.py" "$W/F.ms" "$W/F_frames" --start $((i*PER)) --stop $(((i+1)*PER)) \
    --dt 1 --weighting natural --niter 20000 --prefix F_
else
  i=${SLURM_ARRAY_TASK_ID:-0}; N=${NFRAMES:-592}; PER=$(( (N + 3) / 4 ))
  python3 "$CODE/casa_frames.py" "$W/B.ms" "$W/B_frames" --start $((i*PER)) --stop $(((i+1)*PER))
fi
echo "$(date -Is) done $STEP task=${SLURM_ARRAY_TASK_ID:-}" >> "$STATUS"
