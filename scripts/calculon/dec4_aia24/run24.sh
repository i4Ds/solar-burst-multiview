#!/bin/bash
# 4 December 2015, all 24 coarse channels (12 pairs) with P-AIRCARS upstream, full Stokes (I, Q, U, V) with polcal:
# calibration and self-calibration over the whole scan, one 10 s I/Q/U/V image per 1.28 MHz coarse
# channel at 03:52:26-03:52:36 UT, centred on AIA 193 A (03:52:29.84, 2 s exposure).
# Waits for the extraction (dec4_extract24.sbatch) and the three full-Stokes runs, then
# starts the pairs four at a time, 15 s apart (P-AIRCARS job ids are timestamps).
#   setsid nohup bash ~/mwa/paircars_iquv/dec4_run24.sh > ~/mwa/logs/dec4_run24.out 2>&1 < /dev/null &
set -uo pipefail
SUN=1133236216; CAL=1133236576
P=/scratch/$USER/paircars
O=$HOME/overnight
PAIRS=(62-63 69-70 76-77 84-85 93-94 103-104 113-114 125-126 139-140 153-154 169-170 187-188)
END='done:\|finished with problems\|copy failed\|submission failed'
say() { echo "$(date '+%F %T') $*"; }

until grep -q EXTRACT24_OK ~/mwa/logs/dec4-extract24_*.log 2>/dev/null; do
  grep -q "Error\|error:" ~/mwa/logs/dec4-extract24_*.log 2>/dev/null && { say "extraction failed"; exit 1; }
  sleep 300; done
say "extraction done"
for p in 84-85 125-126 169-170; do
  until grep -q "$END" $O/${SUN}_ch${p}_iquv_iquv.md 2>/dev/null; do sleep 300; done; done
say "full-Stokes runs done"
# the first batch was started as Stokes I (TAG *_aia10s); let it finish before the IQUV runs
while pgrep -u "$USER" -f "series_v2.sh" >/dev/null; do sleep 300; done
say "Stokes I batch done"

run() {
  local p=$1
  SUN=$SUN CAL=$CAL CALDIR=$P/data/${CAL}_ch$p DATEDIR=20151204 \
  SRC_MS=$P/data/${SUN}_ch$p/${SUN}_ch$p.ms METAFITS=$P/data/${SUN}_ch$p/$SUN.metafits \
  TAG=${SUN}_ch${p}_aia10s_iquv LABEL=iquv TRANGE="2015/12/04/03:52:26~2015/12/04/03:52:36" TRES=10 \
  WALL=23:59:00 POL=IQUV POLCAL=1 bash "$HOME/mwa/paircars_iquv/series_v2.sh"
}
for ((i = 0; i < ${#PAIRS[@]}; i += 4)); do
  batch=("${PAIRS[@]:i:4}")
  for p in "${batch[@]}"; do say "start ch$p"; run "$p" & sleep 15; done
  wait
  for p in "${batch[@]}"; do say "ch$p: $(grep "P-AIRCARS: \|images in" $O/${SUN}_ch${p}_aia10s_iquv_iquv.md | tr '\n' ' ')"; done
done
say "ALL24_DONE"
