#!/bin/bash
# 4 December 2015: the 8 coarse-channel pairs without a full-scan run, P-AIRCARS upstream with polcal,
# Stokes I, 10 s images over the whole scan 03:50:06.5-03:54:46.5 UT (28 frames per channel).
# Four pairs at a time, 15 s apart.  Log: ~/mwa/logs/dec4_full16.out, last line FULL16_DONE.
set -uo pipefail
SUN=1133236216; CAL=1133236576
P=/scratch/$USER/paircars
O=$HOME/overnight
PAIRS=(62-63 69-70 76-77 93-94 103-104 113-114 139-140 153-154)
say() { echo "$(date "+%F %T") $*"; }
run() {
  local p=$1
  SUN=$SUN CAL=$CAL CALDIR=$P/data/${CAL}_ch$p DATEDIR=20151204 \
  SRC_MS=$P/data/${SUN}_ch$p/${SUN}_ch$p.ms METAFITS=$P/data/${SUN}_ch$p/$SUN.metafits \
  TAG=${SUN}_ch${p}_full10s LABEL=stokesI TRANGE="2015/12/04/03:50:06.5~2015/12/04/03:54:46.5" TRES=10 \
  WALL=23:59:00 POL=I POLCAL=1 bash "$HOME/mwa/paircars_iquv/series_v2.sh"
}
for ((i = 0; i < ${#PAIRS[@]}; i += 4)); do
  batch=("${PAIRS[@]:i:4}")
  for p in "${batch[@]}"; do say "start ch$p"; run "$p" & sleep 15; done
  wait
  for p in "${batch[@]}"; do say "ch$p: $(grep "P-AIRCARS: \|images in" $O/${SUN}_ch${p}_full10s_stokesI.md | tr "\n" " ")"; done
done
say "FULL16_DONE"
