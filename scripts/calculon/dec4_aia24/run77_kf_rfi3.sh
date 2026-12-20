#!/bin/bash
# 4 Dec 2015, pair 76-77 only, whole scan, with the hand-flagged Cen A copy (_rfiflag: FM channels
# 97.995/98.155/98.795/98.955 MHz flagged) and P-AIRCARS keeping calibrator flags (calculon-new).
# run24_kf.sh gave 76-77 the plain Cen A copy (no hand flags), so 98.56 MHz stayed too bright (19 Dec 2026).
# Second try: the first (run77_kf_rfi.sh) left RESETFLAG at 1, so --do_forcereset_weightflag cleared the hand flags
# on the Cen A copy and the result was bit-identical to the plain copy. RESETFLAG=0 as in cenaflag_run.sh.
# Third try (20 Dec): kfrfi2 calibrated right but hung in the final target flagging (14:54 to 05:09); the log
# watchdog missed it because the Prefect log server filled the log with 500 errors.
set -uo pipefail
SUN=1133236216; CAL=1133236576; P=/scratch/$USER/paircars; p=76-77
source ~/paircars/env.sh >/dev/null 2>&1
cd=$P/data/${CAL}_ch${p}_rfiflag_kf3
[[ -d $cd ]] || timeout 3600 srun -M calc-cpu -p cpu-daily -n 1 -c 1 --mem=2G --time=00:30:00 -J copy-cal-rfi-kf3 \
  cp -a $P/data/${CAL}_ch${p}_rfiflag $cd || { echo "copy failed"; exit 1; }
SUN=$SUN CAL=$CAL CALDIR=$cd DATEDIR=20151204 \
SRC_MS=$P/data/${SUN}_ch$p/${SUN}_ch$p.ms METAFITS=$P/data/${SUN}_ch$p/$SUN.metafits \
TAG=${SUN}_ch${p}_full10s_iquv_kfrfi3 LABEL=iquv TRANGE="2015/12/04/03:50:06.5~2015/12/04/03:54:46.5" TRES=10 \
WALL=23:59:00 POL=IQUV POLCAL=1 RESETFLAG=0 bash "$HOME/mwa/paircars_iquv/series_v3.sh"
echo RUN77C_DONE
