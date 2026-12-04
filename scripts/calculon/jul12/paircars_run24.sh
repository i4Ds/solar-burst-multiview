#!/bin/bash
# 12 July 2014 (1089174016), all 24 coarse channels (12 pairs) with P-AIRCARS upstream, Stokes I
# with polcal, Vir A (1089193288, +5.4 h) as calibrator, 10 s images over the data in the MS,
# 04:20:07-04:23:57 UT (23 frames per channel). P-AIRCARS refuses a time range beyond the data
# (the first try with 04:20:00-04:24:00 made no images); the CASA frames start at 04:20:00.
# Waits for paircars-extract.sbatch, then runs the pairs four at a time, 15 s apart (P-AIRCARS
# job ids are timestamps); the four gallery bands go first.
#   setsid nohup bash ~/mwa/jul12/paircars_run24.sh > ~/mwa/logs/jul12_paircars.out 2>&1 < /dev/null &
# Status: this log (last line JUL12_PAIRCARS_DONE) and ~/qs/jul12.md; per channel
# ~/overnight/1089174016_ch<pair>_full10s_stokesI.md.
set -uo pipefail
SUN=1089174016; CAL=1089193288
P=/scratch/$USER/paircars
Q=/scratch/$USER/mwa/quiet_noon/$SUN
O=$HOME/overnight
PAIRS=(${PAIRS_OVERRIDE:-84-85 125-126 169-170 187-188 62-63 69-70 76-77 93-94 103-104 113-114 139-140 153-154})
say() { echo "$(date '+%F %T') $*"; echo "- $(date '+%F %H:%M') P-AIRCARS: $*" >> ~/qs/jul12.md; }

until grep -q JUL12_EXTRACT_OK ~/mwa/logs/jul12-paircars-extract_*.log 2>/dev/null; do
  grep -qi "error\|cannot\|No such" ~/mwa/logs/jul12-paircars-extract_*.log 2>/dev/null && { say "calibrator extraction failed"; exit 1; }
  sleep 300; done
say "Vir A calibrator MS ready for 12 pairs"

run() {
  local p=$1
  SUN=$SUN CAL=$CAL CALDIR=$P/data/${CAL}_ch$p DATEDIR=20140712 \
  SRC_MS=$Q/${SUN}_ch$p.ms METAFITS=$Q/$SUN.metafits \
  TAG=${SUN}_ch${p}_full10s LABEL=stokesI TRANGE="2014/07/12/04:20:07~2014/07/12/04:23:57" TRES=10 \
  WALL=23:59:00 POL=I POLCAL=1 bash "$HOME/mwa/paircars_iquv/series_v2.sh"
}
for ((i = 0; i < ${#PAIRS[@]}; i += 4)); do
  batch=("${PAIRS[@]:i:4}")
  for p in "${batch[@]}"; do say "start ch$p"; run "$p" & sleep 15; done
  wait
  for p in "${batch[@]}"; do say "ch$p: $(grep "P-AIRCARS: \|images in" $O/${SUN}_ch${p}_full10s_stokesI.md | tr '\n' ' ')"; done
done
say "JUL12_PAIRCARS_DONE"
