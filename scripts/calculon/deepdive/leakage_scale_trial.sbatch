#!/bin/bash
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -n 1
#SBATCH -c 4
#SBATCH --mem=8G
#SBATCH -t 01:00:00
#SBATCH -J leakscale
#SBATCH -o /home2/andre_csillaghy/qs/logs/%x_%j.log
# Trial of leakage_scale_trial.py on one day: sbatch leakage_scale_trial.sbatch <obsid> <channel>
# Status: ~/qs/leakscale_<obsid>_<channel>.md (last line SCALE_OK or SCALE_FAILED).
set -uo pipefail
OBS=$1; CH=$2
ST=$HOME/qs/leakscale_${OBS}_$CH.md
say() { echo "- $(date '+%F %H:%M') $*" | tee -a "$ST"; }
OUT=/scratch/$USER/qs/deepdive/$OBS/leakscale
mkdir -p "$OUT"
export PAIRCARS_ENV=paircars_up_env PAIRCARS_VERSION=new WALKTHROUGH_DIR=$HOME/mwa/walkthrough MPLBACKEND=Agg
source ~/paircars/env.sh >/dev/null 2>&1
conda activate paircars_up_env 2>/dev/null || true
say "job $SLURM_JOB_ID started on $(hostname)"
python ~/qs/leakage_scale_trial.py "$OBS" "$OUT" "$CH" > "$OUT/run_$CH.log" 2>&1
rc=$?
grep -E "^ch |Error|assert|SCALE_TRIAL_DONE" "$OUT/run_$CH.log" | tail -n 14 | sed 's/^/    /' >> "$ST"
if [[ $rc == 0 ]] && grep -q SCALE_TRIAL_DONE "$OUT/run_$CH.log"; then say "SCALE_OK $OUT"
else say "SCALE_FAILED (log $OUT/run_$CH.log)"; exit 1; fi
