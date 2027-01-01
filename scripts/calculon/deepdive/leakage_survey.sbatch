#!/bin/bash
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -n 1
#SBATCH -c 8
#SBATCH --mem=12G
#SBATCH -t 01:00:00
#SBATCH -J leaksurvey
#SBATCH -o /home2/andre_csillaghy/qs/logs/%x_%j.log
# Reads all leakage tables and final maps. Status: ~/qs/leaksurvey.md (SURVEY_OK or SURVEY_FAILED).
set -uo pipefail
ST=$HOME/qs/leaksurvey.md; OUT=/scratch/$USER/qs/deepdive/leaksurvey
say() { echo "- $(date '+%F %H:%M') $*" | tee -a "$ST"; }
mkdir -p "$OUT"
export PAIRCARS_ENV=paircars_up_env PAIRCARS_VERSION=new OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
source ~/paircars/env.sh >/dev/null 2>&1
conda activate paircars_up_env 2>/dev/null || true
say "job $SLURM_JOB_ID started on $(hostname)"
python ~/qs/leakage_survey.py "$OUT" > "$OUT/run.log" 2>&1
rc=$?; tail -n 3 "$OUT/run.log" | sed 's/^/    /' >> "$ST"
if [[ $rc == 0 ]] && grep -q SURVEY_DONE "$OUT/run.log"; then say "SURVEY_OK $OUT"; else say "SURVEY_FAILED (log $OUT/run.log)"; exit 1; fi
