#!/bin/bash
# 4 Dec 2015, full-Stokes P-AIRCARS (upstream + polcal), 10 s images over the scan, one band.
#   PAIR=187-188 nohup bash ~/mwa/paircars_iquv/dec4_iquv_test.sh > ~/mwa/logs/dec4_iquv_PAIR.out 2>&1 &
set -uo pipefail
PAIR=${PAIR:-187-188}
SUN=1133236216; CAL=1133236576
SRC=/scratch/$USER/paircars/data/${SUN}_ch$PAIR   # the input of the Stokes I runs
P=/scratch/$USER/paircars
# 03:50:06.5-03:54:46.5 holds 28 x 10 s.
SUN=$SUN CAL=$CAL CALDIR=$P/data/${CAL}_ch$PAIR DATEDIR=20151204 \
  SRC_MS=$SRC/${SUN}_ch$PAIR.ms METAFITS=$SRC/$SUN.metafits \
  TAG=${SUN}_ch${PAIR}_iquv TRANGE="2015/12/04/03:50:06.5~2015/12/04/03:54:46.5" TRES=10 LABEL=iquv \
  WALL=23:59:00 POL=IQUV POLCAL=1 \
  bash "$HOME/mwa/paircars_iquv/iquv_series.sh"
