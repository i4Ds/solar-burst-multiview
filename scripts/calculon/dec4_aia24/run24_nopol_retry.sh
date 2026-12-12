#!/bin/bash
# Retry of the two pairs that hung in run24_nopol.sh, one at a time.
# 4 December 2015, all 24 coarse channels (12 pairs) again, Stokes I WITHOUT polarisation self-cal
# (--no_polcal), to keep the flux on the Cen A scale. Same as run24.sh otherwise (calibration and
# self-cal over the whole scan, one 10 s image per coarse channel at 03:52:26-03:52:36 UT).
# Reason: the polarisation self-cal raised the flux x1.10 at 97.28 and x1.39 at 98.56 MHz (ch77_steps.py).
# Pair 76-77 uses the Cen A copy with the interference flagged (RESETFLAG=0 keeps those flags).
#   setsid nohup bash ~/mwa/ch77/run24_nopol.sh > ~/mwa/logs/dec4_run24_nopol_retry.out 2>&1 < /dev/null &
set -uo pipefail
SUN=1133236216; CAL=1133236576
P=/scratch/$USER/paircars
O=$HOME/overnight
PAIRS=(103-104 125-126)
say() { echo "$(date '+%F %T') $*"; }
run() {
  local p=$1 caldir=$P/data/${CAL}_ch$1 reset=1
  [[ $p == 76-77 ]] && { caldir=$P/data/${CAL}_ch${p}_rfiflag; reset=0; }
  SUN=$SUN CAL=$CAL CALDIR=$caldir DATEDIR=20151204 RESETFLAG=$reset \
  SRC_MS=$P/data/${SUN}_ch$p/${SUN}_ch$p.ms METAFITS=$P/data/${SUN}_ch$p/$SUN.metafits \
  TAG=${SUN}_ch${p}_aia10s_nopol LABEL=stokesI TRANGE="2015/12/04/03:52:26~2015/12/04/03:52:36" TRES=10 \
  WALL=23:59:00 POL=I POLCAL=0 bash "$HOME/mwa/paircars_iquv/series_v3.sh"
}
for ((i = 0; i < ${#PAIRS[@]}; i += 1)); do
  batch=("${PAIRS[@]:i:1}")
  for p in "${batch[@]}"; do say "start ch$p"; run "$p" & sleep 15; done
  wait
  for p in "${batch[@]}"; do say "ch$p: $(grep "P-AIRCARS: \|images in" $O/${SUN}_ch${p}_aia10s_nopol_stokesI.md | tr '\n' ' ')"; done
done
say "RETRY2_NOPOL_DONE"
