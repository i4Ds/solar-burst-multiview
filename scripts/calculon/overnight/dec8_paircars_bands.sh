#!/bin/bash
# P-AIRCARS of 8 December 2015 noon (1133581016). Same 4 s / 280 s recipe
# as Figure 4 P-AIRCARS. Calibrator Cen A (1133571896, job 1125024) is
# already extracted under quiet_noon.
#
#   export SUNJOB=<asvo job id>
#   setsid nohup bash ~/overnight/bin/dec8_paircars_bands.sh \
#     > ~/overnight/dec8_paircars_bands.log 2>&1 < /dev/null &
set -uo pipefail
MAIL=andre.csillaghy@fhnw.ch
BIN=$HOME/overnight/bin
DL=/mnt/nas05/data02/MWA_data/data/mwa_data2
W=/scratch/$USER/mwa/quiet2015
QN=/scratch/$USER/mwa/quiet_noon
P=/scratch/$USER/paircars
SUN=1133581016
SUNJOB="${SUNJOB:?set SUNJOB to the 4 s ASVO job id}"
CAL=1133571896
TRANGE="2015/12/08/03:36:48~2015/12/08/03:41:28"
TRES=280
PAIRS=(84-85 125-126 169-170 187-188)
ST=$HOME/overnight/dec8_paircars_bands.md
log() { echo "- $(date '+%Y-%m-%d %H:%M') $*" | tee -a "$ST"; }
notify() {
  sbatch -M calc-cpu -p cpu-daily --time=00:01:00 -n1 -c1 --mem=50M \
    -J "d8pc: ${*:0:90}" -o /dev/null --mail-type=END --mail-user=$MAIL \
    --wrap true >/dev/null 2>&1 || true
  log "$*"
}
waitjob() { while squeue -M calc-cpu -h -j "$1" 2>/dev/null | grep -q .; do sleep 60; done; }
jid() { awk '{print $4}'; }

mkdir -p "$HOME/overnight" "$HOME/mwa/logs" "$W/$SUN"
echo "# 8 Dec P-AIRCARS, started $(date '+%Y-%m-%d %H:%M')" >> "$ST"
cd "$HOME/mwa" || exit 1

tar="$DL/${SUN}_${SUNJOB}_ms.tar"
if [[ ! -f $tar ]]; then
  notify "waiting for $tar"
  for i in $(seq 1 480); do
    [[ -f $tar ]] && break
    sleep 180
  done
fi
[[ -f $tar ]] || { notify "4 s Sun tar never arrived"; exit 1; }

j=$(sbatch -M calc-cpu -p cpu-daily --time=02:00:00 -n1 -c1 --mem=4G \
    -J extract-d8pc -o logs/extract-d8pc_%j.log \
    --wrap "OBS=$SUN JOB=$SUNJOB bash $BIN/extract-quiet-4s.sh" | jid)
log "extract job $j"
waitjob "$j"
grep -q EXTRACT_OK logs/extract-d8pc_${j}.log || {
  notify "extraction failed"
  exit 1
}

for pair in "${PAIRS[@]}"; do
  SUNMS=$W/$SUN/${SUN}_ch${pair}.ms
  CALMS=$QN/$CAL/${CAL}_ch${pair}.ms
  if [[ ! -d $SUNMS || ! -d $CALMS ]]; then
    notify "missing MS for ch${pair}"
    continue
  fi
  CALDIR=$P/data/${CAL}_ch${pair}
  mkdir -p "$CALDIR"
  if [[ ! -d $CALDIR/$(basename "$CALMS") ]]; then
    cp -a "$CALMS" "$QN/$CAL/${CAL}.metafits" "$CALDIR/"
  fi
  notify "starting P-AIRCARS self-cal ch${pair}"
  SUN=$SUN CAL=$CAL CALDIR=$CALDIR DATEDIR=20151208 \
    SRC_MS=$SUNMS METAFITS=$W/$SUN/${SUN}.metafits \
    TAG=${SUN}_ch${pair} TRANGE="$TRANGE" TRES=$TRES LABEL=quiet \
    bash "$BIN/burst_series.sh"
  notify "starting P-AIRCARS no-self-cal ch${pair}"
  SUN=$SUN CAL=$CAL CALDIR=$CALDIR DATEDIR=20151208 \
    SRC_MS=$SUNMS METAFITS=$W/$SUN/${SUN}.metafits \
    TAG=${SUN}_ch${pair}_noself TRANGE="$TRANGE" TRES=$TRES LABEL=noself \
    EXTRA="--no_selfcal --keep_calibrated_ms" \
    bash "$BIN/burst_series.sh"
done
notify "8 Dec P-AIRCARS finished"
