#!/bin/bash
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -n 1
#SBATCH -c 16
#SBATCH --mem=96G
#SBATCH -t 23:59:00
#SBATCH -J aug27-wt-nb
#SBATCH -o /home2/andre_csillaghy/qs/logs/%x_%j.log
# Deep dive 27 August 2014: the step-by-step calibration notebook (walkthrough/paircars_walkthrough_aug27.py)
# on 216.3/217.6 MHz (the pair whose ratio is 0.87), compared with the reference run of aug27_wt_ref.sbatch (submit with
# --dependency=afterok:<that job>). Runs the cells with run_py_cells.py (no Jupyter on calculon) and saves
# every figure under its section number in /scratch/$USER/qs/deepdive/1093148224/wt/figs.
# Status: ~/qs/deepdive_aug27.md (last line WT_NB_OK or WT_NB_FAILED).
set -uo pipefail
ST=$HOME/qs/deepdive_aug27.md
say() { echo "- $(date '+%F %H:%M') $*" | tee -a "$ST"; }
W=$HOME/mwa/walkthrough
FIG=/scratch/$USER/qs/deepdive/1093148224/wt/figs
export PAIRCARS_ENV=paircars_up_env PAIRCARS_VERSION=new WALKTHROUGH_DIR=$W MPLBACKEND=Agg
source ~/paircars/env.sh >/dev/null 2>&1
conda activate paircars_up_env 2>/dev/null || true
say "notebook started on $(hostname), $(python --version 2>&1)"
cd "$W"
python run_py_cells.py paircars_walkthrough_aug27.py "$FIG" > "$FIG.log" 2>&1
rc=$?
tail -n 3 "$FIG.log" | sed 's/^/    /' >> "$ST"
if [[ $rc == 0 ]] && grep -q PY_CELLS_OK "$FIG.log"; then say "$(ls $FIG/*.png | wc -l) figures in $FIG; WT_NB_OK"
else say "WT_NB_FAILED (log $FIG.log)"; exit 1; fi
