#!/bin/bash
# 4 December 2015, all 24 coarse channels (12 pairs), full Stokes with polarisation self-calibration,
# 10 s images over the whole scan 03:50:06.5-03:54:46.5 UT (28 frames; frame 15 is the AIA time):
# the run24.sh / full16.sh runs again with P-AIRCARS keeping the calibrator flags in its first bandpass round
# (calculon default `new` = tag calculon-new, bb30cde59, since 17 Dec 2026; walkthrough B3.4).
# Same inputs and settings as run24.sh (series_v3.sh with its default flag reset = series_v2.sh), but the
# whole scan as in full16.sh, so it also gives the Highlight 1 movie. (First started 17 Dec 12:52 for the
# AIA frame only, TAG *_aia10s_iquv_kf; stopped after 25 min and restarted like this.) Each pair gets its own Cen A copy (<CAL>_ch<p>_kf); the originals are
# not touched. Pair 76-77 uses the plain Cen A copy, without our hand flags, as run24.sh did.
# Question: does the 98.56/97.28 MHz ratio drop from 1.47, and do the other pairs change?
# Start detached on the login node:
#   setsid nohup bash ~/mwa/dec4_aia24/run24_kf.sh > ~/mwa/logs/dec4_run24_kf.out 2>&1 < /dev/null &
# Status per pair: ~/overnight/1133236216_ch<p>_full10s_iquv_kf_iquv.md
set -uo pipefail
SUN=1133236216; CAL=1133236576
P=/scratch/$USER/paircars
O=$HOME/overnight
# PAIRS="93-94 ..." bash run24_kf.sh runs only those pairs (18 Dec 2026: the 5 left when the 93-94 copy hung).
PAIRS=(${PAIRS:-62-63 69-70 76-77 84-85 93-94 103-104 113-114 125-126 139-140 153-154 169-170 187-188})
say() { echo "$(date '+%F %T') $*"; }

source ~/paircars/env.sh >/dev/null 2>&1
paircars-version 2>/dev/null | head -5
python -c "import inspect, paircars.pipeline.basic_cal as b; \
assert 'restore_flag=False' in inspect.getsource(b.run_postcal_flag)" \
  || { say "default P-AIRCARS does not keep the calibrator flags; stopping"; exit 1; }
say "default P-AIRCARS keeps the calibrator flags"

run() {
  local p=$1 cd=$P/data/${CAL}_ch${p}_kf
  if [[ ! -d $cd ]]; then
    timeout 3600 srun -M calc-cpu -p cpu-daily -n 1 -c 1 --mem=2G --time=00:30:00 -J copy-cal-kf-$p \
      cp -a $P/data/${CAL}_ch$p $cd || { say "ch$p: Cen A copy failed"; return 1; }
  fi
  SUN=$SUN CAL=$CAL CALDIR=$cd DATEDIR=20151204 \
  SRC_MS=$P/data/${SUN}_ch$p/${SUN}_ch$p.ms METAFITS=$P/data/${SUN}_ch$p/$SUN.metafits \
  TAG=${SUN}_ch${p}_full10s_iquv_kf LABEL=iquv TRANGE="2015/12/04/03:50:06.5~2015/12/04/03:54:46.5" TRES=10 \
  WALL=23:59:00 POL=IQUV POLCAL=1 bash "$HOME/mwa/paircars_iquv/series_v3.sh"
}
for ((i = 0; i < ${#PAIRS[@]}; i += 4)); do
  batch=("${PAIRS[@]:i:4}")
  for p in "${batch[@]}"; do say "start ch$p"; run "$p" & sleep 15; done
  wait
  for p in "${batch[@]}"; do
    say "ch$p: $(grep "P-AIRCARS: \|images in" $O/${SUN}_ch${p}_full10s_iquv_kf_iquv.md 2>/dev/null | tr '\n' ' ')"
  done
done
say "ALL24_KF_DONE"
