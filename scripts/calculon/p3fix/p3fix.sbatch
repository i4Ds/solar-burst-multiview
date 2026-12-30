#!/bin/bash
# One-change P-AIRCARS runs of 7 Oct 2025: control (as now) and byname (calibrator tables
# matched by tile name). Array: 0-3 control, 4-7 byname, channels 69 120 177 210.
# Results: /scratch/$USER/paircars/out/p3{c,b}2_1443844816_ch<ch>/; status ../status.txt
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -J p3fix
#SBATCH -n 1
#SBATCH -c 1
#SBATCH --mem=8G
#SBATCH -t 23:59:00
#SBATCH --array=0-7
#SBATCH -o /scratch/andre_csillaghy/qs-cmp/p3fix/logs/%x_%A_%a.log
set -uo pipefail
R=/scratch/$USER/qs-cmp/p3fix
modes=(control control control control byname byname byname byname)
chans=(69 120 177 210 69 120 177 210)
m=${modes[$SLURM_ARRAY_TASK_ID]}; ch=${chans[$SLURM_ARRAY_TASK_ID]}
st() { echo "$(date +%F_%T) $m ch$ch $*" >> "$R/status.txt"; }
st "start on $(hostname)"
source "$HOME/mwa/mwa-env.sh" >/dev/null 2>&1 || true
unset PAIRCARS_ENV
export PAIRCARS_VERSION=new
source "$HOME/paircars/env.sh" >/dev/null 2>&1
export PYTHONPATH=$HOME/mwa/qs/bin OPENBLAS_NUM_THREADS=1
cd "$HOME/mwa/qs/bin"
python "$R/bin/p3fix.py" "$m" "$ch"
rc=$?
st "pc_run exit $rc"
