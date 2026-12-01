#!/bin/bash
# Pull 4 December and 3 December noon P-AIRCARS cubes when they appear,
# then rebuild the 4×2 comparison.
set -u
ROOT=/Users/csillag/Projects/solar-burst-multiview
DATA=$ROOT/data/quiet2015
PYTHON=/Users/csillag/miniforge3/envs/solar-burst-multiview/bin/python
export PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
for i in $(seq 1 40); do
  rsync -az -e "ssh -o ConnectTimeout=15 -o BatchMode=yes" \
    "calculon:/scratch/andre_csillaghy/overnight/analysis/1133236216_ch*_quiet.npz" \
    "calculon:/scratch/andre_csillaghy/overnight/analysis/1133149792_ch*_quiet.npz" \
    "$DATA/" 2>/dev/null || true
  "$PYTHON" "$ROOT/scripts/quiet_casa_vs_paircars.py"
  n=0
  [[ -f $ROOT/figures/quiet2015/dec4_casa_vs_paircars.png ]] && n=$((n + 1))
  [[ -f $ROOT/figures/quiet2015/dec3noon_casa_vs_paircars.png ]] && n=$((n + 1))
  echo "$(date '+%Y-%m-%d %H:%M') ready=$n"
  [[ $n -eq 2 ]] && break
  sleep 180
done
