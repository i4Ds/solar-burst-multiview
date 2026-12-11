#!/bin/bash
# Pair 76-77 of 4 December 2015, Cen A interference flagged (as run_rfiflag.sh), keeping P-AIRCARS
# intermediate data (--keep_backup --keep_calibrated_ms --make_msplot) to follow 97.28 vs 98.56 MHz
# through each step. One 10 s full-Stokes image at the AIA time.
# Status: ~/overnight/1133236216_ch76-77_keep_iquv.md
P=/scratch/$USER/paircars; SUN=1133236216; CAL=1133236576; p=76-77
SUN=$SUN CAL=$CAL CALDIR=$P/data/${CAL}_ch${p}_rfiflag DATEDIR=20151204 \
SRC_MS=$P/data/${SUN}_ch$p/${SUN}_ch$p.ms METAFITS=$P/data/${SUN}_ch$p/$SUN.metafits \
TAG=${SUN}_ch${p}_keep LABEL=iquv TRANGE="2015/12/04/03:52:26~2015/12/04/03:52:36" TRES=10 \
WALL=23:59:00 POL=IQUV POLCAL=1 RESETFLAG=0 EXTRA="--keep_backup --keep_calibrated_ms --make_msplot" \
bash $HOME/mwa/paircars_iquv/series_v3.sh
