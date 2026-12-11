#!/bin/bash
# Weak bursts, route C (P-AIRCARS): self-cal on 2 s / 160 kHz, apply to 0.5 s,
# running-median residual, P-AIRCARS imaging of RESIDUAL_DATA every 0.5 s.
# Needs base.ms from routeB.sbatch prep, and METAFITS of 1133148288.
#   sbatch -M calc-cpu --export=ALL,METAFITS=/path/1133148288.metafits ~/mwa/weakbursts/routeC.sbatch
#SBATCH --job-name=wb-routeC
#SBATCH --partition=cpu-daily
#SBATCH --time=23:59:00
#SBATCH -n1 -c16 --mem=64G
#SBATCH --output=/home2/andre_csillaghy/mwa/logs/%x_%j.log
set -euo pipefail
source "$HOME/paircars/env.sh"
export PYTHONPATH="$HOME/mwa/weakbursts/src"
W=/scratch/$USER/mwa/weakbursts/1133148288_187-188
CODE=$HOME/mwa/weakbursts
: "${METAFITS:?set METAFITS}"
export TMPDIR="$W/tmp"; mkdir -p "$TMPDIR"
STATUS=$CODE/status_routeC.txt
echo "$(date -Is) start job=$SLURM_JOB_ID" >> "$STATUS"
python3 "$CODE/prep.py" Cself --work "$W"
CALDIR=$W/C_selfcal/caltables; mkdir -p "$CALDIR"
if ! ls "$CALDIR"/*.gcal >/dev/null 2>&1; then
  python3 "$CODE/paircars_selfcal.py" "$W/C_selfcal/1133148288_ch_187-188_selfcal.ms" "$METAFITS" "$W/C_selfcal/work" "$CALDIR"
fi
echo "$(date -Is) selfcal tables: $(ls $CALDIR)" >> "$STATUS"
python3 "$CODE/prep.py" Capply --work "$W" --caldir "$CALDIR"
run-mwa-imaging "$W/C.ms" --workdir "$W/C_imaging" --outdir "$W/C_frames" \
  --datacolumn RESIDUAL_DATA --pol I --timeres 0.5 --no_multiscale --cpu_frac 0.8 --mem_frac 0.6
echo "$(date -Is) done" >> "$STATUS"
