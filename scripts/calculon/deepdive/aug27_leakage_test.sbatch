#!/bin/bash
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -n 1
#SBATCH -c 16
#SBATCH --mem=96G
#SBATCH -t 12:00:00
#SBATCH -J aug27-leaktest
#SBATCH -o /home2/andre_csillaghy/qs/logs/%x_%j.log
# Deep dive 27 August 2014: leakage test on 216.31/217.60 MHz (aug27_leakage_test.py).
# Status: ~/qs/deepdive_aug27.md (last line LEAK_OK or LEAK_FAILED).
set -uo pipefail
ST=$HOME/qs/deepdive_aug27.md
say() { echo "- $(date '+%F %H:%M') $*" | tee -a "$ST"; }
OUT=/scratch/$USER/qs/deepdive/1093148224/leaktest
mkdir -p "$OUT"
export PAIRCARS_ENV=paircars_up_env PAIRCARS_VERSION=new WALKTHROUGH_DIR=$HOME/mwa/walkthrough MPLBACKEND=Agg
source ~/paircars/env.sh >/dev/null 2>&1
conda activate paircars_up_env 2>/dev/null || true
say "leakage test started on $(hostname)"
python ~/qs/aug27_leakage_test.py "$OUT" > "$OUT/run.log" 2>&1
rc=$?
grep -E "with the D table|LEAK_TEST_DONE|Error|assert" "$OUT/run.log" | tail -n 8 | sed 's/^/    /' >> "$ST"
if [[ $rc == 0 ]] && grep -q LEAK_TEST_DONE "$OUT/run.log"; then say "leakage test figure in $OUT; LEAK_OK"
else say "LEAK_FAILED (log $OUT/run.log)"; exit 1; fi
