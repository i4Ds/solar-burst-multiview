#!/bin/bash
# Pair 76-77 of 4 December 2015 as ch77_run_keep.sh, but with the Sun's fine channels at 98.80 and
# 98.96 MHz flagged (top2flag_prep.py). Question: is the 98.56/97.28 MHz flux ratio then ~1 instead of 1.27?
# Same settings and kept intermediates as the keep run, so the two can be compared step by step.
# Start detached on the login node:
#   setsid nohup bash ~/mwa/dec4_aia24/top2flag_run.sh > ~/overnight/1133236216_ch76-77_top2flag.log 2>&1 < /dev/null &
# Status: ~/overnight/1133236216_ch76-77_top2flag_iquv.md
set -euo pipefail
P=/scratch/$USER/paircars; SUN=1133236216; CAL=1133236576; p=76-77; TAG=${SUN}_ch${p}_top2flag
D=$P/data/$TAG; CD=$P/data/${CAL}_ch${p}_rfiflag_top2flag   # own Cen A copy: two tests run at once
if [[ ! -f $D/${SUN}_ch$p.ms/.reset ]]; then
  srun -M calc-cpu -p cpu-daily -n 1 -c 4 --mem=16G --time=01:00:00 -J prep-$TAG bash -c "
    set -e; mkdir -p $D; rm -rf $D/${SUN}_ch$p.ms
    cp -a $P/data/${SUN}_ch$p/${SUN}_ch$p.ms $P/data/${SUN}_ch$p/$SUN.metafits $D/
    rm -rf $CD; cp -a $P/data/${CAL}_ch${p}_rfiflag $CD
    export PAIRCARS_ENV=paircars_up_env; source ~/paircars/env.sh >/dev/null 2>&1
    python $HOME/mwa/dec4_aia24/top2flag_prep.py $D/${SUN}_ch$p.ms"
fi
SUN=$SUN CAL=$CAL CALDIR=$CD DATEDIR=20151204 \
SRC_MS=$D/${SUN}_ch$p.ms METAFITS=$D/$SUN.metafits \
TAG=$TAG LABEL=iquv TRANGE="2015/12/04/03:52:26~2015/12/04/03:52:36" TRES=10 \
WALL=23:59:00 POL=IQUV POLCAL=1 RESETFLAG=0 EXTRA="--keep_backup --keep_calibrated_ms --make_msplot" \
bash $HOME/mwa/paircars_iquv/series_v3.sh
