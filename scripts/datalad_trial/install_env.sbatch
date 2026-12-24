#!/bin/bash
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -n 1 -c 2 --mem=8G --time=01:00:00
#SBATCH -J datalad-env
#SBATCH -o /scratch/andre_csillaghy/datalad_trial/logs/install_env-%j.out
# DataLad trial, step 1: separate env datalad-trial (git-annex is on conda-forge for linux-64).
set -euo pipefail
OUT=/scratch/andre_csillaghy/datalad_trial/status
~/paircars/miniforge3/bin/mamba create -y -n datalad-trial -c conda-forge python datalad git-annex datalad-container
E=~/paircars/miniforge3/envs/datalad-trial/bin
{ echo "datalad: $($E/datalad --version)"; echo "git-annex: $($E/git-annex version | head -1)"; echo "done: $(date -Is)"; } > $OUT/install_env.txt
