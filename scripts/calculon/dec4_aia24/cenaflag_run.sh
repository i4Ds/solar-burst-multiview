#!/bin/bash
# Pair 76-77 of 4 December 2015 as ch77_run_keep.sh, but with P-AIRCARS patched to keep the flags we set
# by hand on the Cen A interference channels (98.00, 98.16, 98.80, 98.96 MHz): run_postcal_flag in
# basic_cal.py calls single_ms_flag with restore_flag=False (default True unflags everything, walkthrough B3.4).
# Code: ~/paircars/P-AIRCARS-keepflag (fd52fd4ce + that one change), env paircars_kf_env.
# Question: is the 98.56/97.28 MHz flux ratio then ~1 instead of 1.27?
# Start detached on the login node:
#   setsid nohup bash ~/mwa/dec4_aia24/cenaflag_run.sh > ~/overnight/1133236216_ch76-77_cenaflag.log 2>&1 < /dev/null &
# Status: ~/overnight/1133236216_ch76-77_cenaflag_iquv.md
set -euo pipefail
P=/scratch/$USER/paircars; SUN=1133236216; CAL=1133236576; p=76-77; TAG=${SUN}_ch${p}_cenaflag
CD=$P/data/${CAL}_ch${p}_rfiflag_cenaflag   # own Cen A copy: two tests run at once
[[ -d $CD ]] || srun -M calc-cpu -p cpu-daily -n 1 -c 1 --mem=2G --time=00:30:00 -J copy-cal-$TAG \
  cp -a $P/data/${CAL}_ch${p}_rfiflag $CD
PAIRCARS_ENV=paircars_kf_env \
SUN=$SUN CAL=$CAL CALDIR=$CD DATEDIR=20151204 \
SRC_MS=$P/data/${SUN}_ch$p/${SUN}_ch$p.ms METAFITS=$P/data/${SUN}_ch$p/$SUN.metafits \
TAG=$TAG LABEL=iquv TRANGE="2015/12/04/03:52:26~2015/12/04/03:52:36" TRES=10 \
WALL=23:59:00 POL=IQUV POLCAL=1 RESETFLAG=0 EXTRA="--keep_backup --keep_calibrated_ms --make_msplot" \
bash $HOME/mwa/paircars_iquv/series_v3.sh
