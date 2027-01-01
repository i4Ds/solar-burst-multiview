#!/bin/bash
# Tests again on finished days (qs/qa_refresh.py), one array task per day.
#   sbatch -M calc-cpu --array=0-7 qa_refresh.sbatch <out> [--apply] <obsid> ...
#SBATCH --job-name=qs-qaref
#SBATCH --partition=cpu-daily
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=16G
#SBATCH --time=01:30:00
#SBATCH --output=/home2/%u/qs/logs/qa_refresh-%A_%a.out
set -uo pipefail
QS_BIN=${QS_BIN:-$HOME/mwa/qs/bin}
unset PAIRCARS_ENV; export PAIRCARS_VERSION=new
source "$HOME/paircars/env.sh" >/dev/null 2>&1
export PYTHONPATH=$QS_BIN OPENBLAS_NUM_THREADS=1 MPLBACKEND=Agg
cd "$QS_BIN" || exit 1
out=$1; shift; ap=; [[ $1 == --apply ]] && { ap=--apply; shift; }
days=("$@"); o=${days[$SLURM_ARRAY_TASK_ID]}
python -m qs.qa_refresh /scratch/$USER/qs "$out" $ap "$o"
