#!/bin/bash
# Runs after the two jul12_rfi.sbatch jobs (afterany): comparison figure and numbers
# in /scratch/$USER/qs-cmp/jul12rfi/compare.{svg,json}.
#   sbatch -M calc-cpu --dependency=afterany:<ref>:<flag> ~/mwa/qs/bin/jul12_rfi_compare.sbatch
#SBATCH --job-name=jul12-rfi-cmp
#SBATCH --partition=cpu-daily
#SBATCH --cpus-per-task=1
#SBATCH --mem=8G
#SBATCH --time=01:00:00
#SBATCH --output=/scratch/%u/qs-cmp/jul12rfi/logs/%x-%j.out
unset PAIRCARS_ENV; export PAIRCARS_VERSION=new
source "$HOME/paircars/env.sh" >/dev/null 2>&1
python "$HOME/mwa/qs/bin/jul12_rfi_compare.py" /scratch/$USER/qs-cmp/jul12rfi/compare
