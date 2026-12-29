#!/bin/bash
# Runs after the rfiflag_test.sbatch array (afterany): figures and numbers per day in
# /scratch/$USER/qs-cmp/rfiflag/compare/<sun>.{svg,png,json} and summary.json.
#   sbatch -M calc-cpu --dependency=afterany:<array job> ~/mwa/qs/bin/rfiflag_compare.sbatch <sun> ...
#SBATCH --job-name=rfiflag-cmp
#SBATCH --partition=cpu-daily
#SBATCH --cpus-per-task=1
#SBATCH --mem=8G
#SBATCH --time=02:00:00
#SBATCH --output=/scratch/%u/qs-cmp/rfiflag/logs/%x-%j.out
unset PAIRCARS_ENV; export PAIRCARS_VERSION=new
source "$HOME/paircars/env.sh" >/dev/null 2>&1
python "$HOME/mwa/qs/bin/rfiflag_compare.py" /scratch/$USER/qs-cmp/rfiflag/compare "$@"
echo RFIFLAG_COMPARE_DONE
