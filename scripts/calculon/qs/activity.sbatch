#!/bin/bash
# Solar activity of quiet-Sun days and the hand-off list (qs/activity.py).
#   sbatch -M calc-cpu ~/mwa/qs/bin/qs/activity.sbatch --all      every day
#   sbatch -M calc-cpu ~/mwa/qs/bin/qs/activity.sbatch <obsid>    one day
#SBATCH --job-name=qs-activity
#SBATCH --partition=cpu-daily
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=04:00:00
#SBATCH --output=/home2/%u/qs/logs/activity-%j.out
unset PAIRCARS_ENV; export PAIRCARS_VERSION=new
source "$HOME/paircars/env.sh" >/dev/null 2>&1
cd "$HOME/mwa/qs/bin" && PYTHONPATH=. python -m qs.activity /scratch/$USER/qs "$@"
echo ACTIVITY_JOB_DONE
