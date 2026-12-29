#!/bin/bash
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -n 1
#SBATCH -c 2
#SBATCH --mem=16G
#SBATCH -t 01:00:00
#SBATCH -J aug27-results
#SBATCH -o /home2/andre_csillaghy/qs/logs/%x_%j.log
# Deep dive 27 August 2014: figures of the pipeline results (aug27_results.py). Status: ~/qs/deepdive_aug27.md
OUT=/scratch/$USER/qs/deepdive/1093148224/results
PY=/home2/andre_csillaghy/paircars/miniforge3/envs/paircars_up_env/bin/python
$PY ~/mwa/qs/bin/aug27_results.py $OUT > $OUT.log 2>&1
grep -q RESULTS_OK $OUT.log && echo "- $(date '+%F %H:%M') results figures: $(ls $OUT/*.png | wc -l) in $OUT; RESULTS_OK" >> ~/qs/deepdive_aug27.md \
  || echo "- $(date '+%F %H:%M') RESULTS_FAILED (log $OUT.log)" >> ~/qs/deepdive_aug27.md
