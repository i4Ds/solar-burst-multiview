#!/bin/bash
#SBATCH -M calc-cpu -p cpu-daily -n 1 -c 4 --mem=8G -t 06:00:00 -J qs2013-oberoi
#SBATCH -o /scratch/andre_csillaghy/qs2013_full/oberoi_log_%A_%a.log
# Oberoi et al. 2017 solar flux from the shortest baselines (oberoi_short.py), 1 Dec 2015 Sun,
# one coarse channel per task, input = P-AIRCARS's split target MS of the self-cal-only runs
# (the normalised cross-correlation does not depend on the antenna gains).
#   mkdir -p /scratch/$USER/qs2013_full/oberoi && sbatch --array=0-5 ~/mwa/qs2013/oberoi-short.sbatch
#   baselines near 10 wavelengths (the paper): sbatch --array=0-5 --export=ALL,WL=10 ~/mwa/qs2013/oberoi-short.sbatch
set -euo pipefail
CH=(84 85 125 126 169 170); PR=(84-85 84-85 125-126 125-126 169-170 169-170)
ch=${CH[$SLURM_ARRAY_TASK_ID]}; pair=${PR[$SLURM_ARRAY_TASK_ID]}
W=$(ls -d /scratch/$USER/paircars/work/qs2013_none_ch$pair/20151201/*_target | head -1)
ms=$(ls -d $W/target_1132976944_ch_${ch}_t_*.ms | head -1)
unset PAIRCARS_ENV; export PAIRCARS_VERSION=new
source ~/paircars/env.sh >/dev/null 2>&1
echo "ch $ch ms $ms"
python ~/mwa/qs2013/oberoi_short.py $ms /scratch/$USER/qs/1132976944/raw/1132976944.metafits \
  /scratch/$USER/qs2013_full/oberoi${WL:+_${WL}wl}/ch$ch 6 ${WL:-}
