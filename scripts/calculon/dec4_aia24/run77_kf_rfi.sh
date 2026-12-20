#!/bin/bash
# 4 Dec 2015, pair 76-77 only, whole scan, with the hand-flagged Cen A copy (_rfiflag: FM channels
# 97.995/98.155/98.795/98.955 MHz flagged) and P-AIRCARS keeping calibrator flags (calculon-new).
# run24_kf.sh gave 76-77 the plain Cen A copy (no hand flags), so 98.56 MHz stayed too bright (19 Dec 2026).
set -uo pipefail
SUN=1133236216; CAL=1133236576; P=/scratch/$USER/paircars; p=76-77
source ~/paircars/env.sh >/dev/null 2>&1
cd=$P/data/${CAL}_ch${p}_rfiflag_kf
[[ -d $cd ]] || timeout 3600 srun -M calc-cpu -p cpu-daily -n 1 -c 1 --mem=2G --time=00:30:00 -J copy-cal-rfi-kf \
  cp -a $P/data/${CAL}_ch${p}_rfiflag $cd || { echo "copy failed"; exit 1; }
SUN=$SUN CAL=$CAL CALDIR=$cd DATEDIR=20151204 \
SRC_MS=$P/data/${SUN}_ch$p/${SUN}_ch$p.ms METAFITS=$P/data/${SUN}_ch$p/$SUN.metafits \
TAG=${SUN}_ch${p}_full10s_iquv_kfrfi LABEL=iquv TRANGE="2015/12/04/03:50:06.5~2015/12/04/03:54:46.5" TRES=10 \
WALL=23:59:00 POL=IQUV POLCAL=1 bash "$HOME/mwa/paircars_iquv/series_v3.sh"
echo RUN77_DONE
