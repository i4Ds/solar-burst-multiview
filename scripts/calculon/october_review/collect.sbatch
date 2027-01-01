#!/bin/bash
# October 2026 board review: read-only collection of run facts and maps (collect.py).
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -J oct_review
#SBATCH -n 1
#SBATCH -c 2
#SBATCH --mem=8G
#SBATCH --time=03:00:00
#SBATCH -o /scratch/andre_csillaghy/october_review/collect-%j.log
PY=$HOME/paircars/miniforge3/envs/paircars_env/bin/python
$PY -c "import casacore.tables" || { echo "no casacore in $PY"; exit 1; }
$PY $HOME/mwa/october_review/collect.py /scratch/andre_csillaghy/october_review
