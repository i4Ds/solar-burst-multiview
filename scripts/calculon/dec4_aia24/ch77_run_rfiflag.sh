#!/bin/bash
# Pair 76-77 of 4 December 2015 again, with the Cen A interference channels flagged (flag_cena.py).
# Full Stokes with polcal, 10 s over the whole scan. Status: ~/overnight/1133236216_ch76-77_rfiflag_iquv.md
P=/scratch/$USER/paircars; SUN=1133236216; CAL=1133236576; p=76-77
SUN=$SUN CAL=$CAL CALDIR=$P/data/${CAL}_ch${p}_rfiflag DATEDIR=20151204 \
SRC_MS=$P/data/${SUN}_ch$p/${SUN}_ch$p.ms METAFITS=$P/data/${SUN}_ch$p/$SUN.metafits \
TAG=${SUN}_ch${p}_rfiflag LABEL=iquv TRANGE="2015/12/04/03:50:06.5~2015/12/04/03:54:46.5" TRES=10 \
WALL=23:59:00 POL=IQUV POLCAL=1 RESETFLAG=0 bash $HOME/mwa/paircars_iquv/series_v3.sh
