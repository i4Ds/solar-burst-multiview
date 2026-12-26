#!/bin/bash
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -n 1
#SBATCH -c 2
#SBATCH --mem=8G
#SBATCH -t 01:00:00
#SBATCH -J sep17-dtable
#SBATCH -o /home2/andre_csillaghy/qs/logs/%x_%j.log
# 17 Sep 2014 deep dive: amplitude and phase coherence of the pipeline's D tables (sep17_dtable.py).
ST=$HOME/qs/deepdive_sep17.md
source ~/paircars/env.sh >/dev/null 2>&1; conda activate paircars_up_env 2>/dev/null || true
python ~/mwa/deepdive/sep17_dtable.py && echo "- $(date '+%F %H:%M') D-table numbers in /scratch/$USER/qs/deepdive/1094959208/wt/dtable.json; DTABLE_OK" >> $ST \
  || echo "- $(date '+%F %H:%M') D-table script failed (log ~/qs/logs/sep17-dtable_$SLURM_JOB_ID.log); DTABLE_FAILED" >> $ST
