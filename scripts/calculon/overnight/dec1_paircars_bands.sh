#!/bin/bash
# P-AIRCARS of 1 December 2015 noon (1132976944). Measurement sets are
# already on scratch (0.5 s Sun, 4 s Cen A). The first run used
# 03:48:50–03:53:39, which sits outside the split MS
# (03:48:54.50–03:53:34.50). Interior window matches the 4 December fix.
#
#   setsid nohup bash ~/overnight/bin/dec1_paircars_bands.sh \
#     > ~/overnight/dec1_paircars_bands.log 2>&1 < /dev/null &
set -uo pipefail
MAIL=andre.csillaghy@fhnw.ch
BIN=$HOME/overnight/bin
QN=/scratch/$USER/mwa/quiet_noon
P=/scratch/$USER/paircars
S=/scratch/$USER/overnight
SUN=1132976944
CAL=1132966928
# Split MS samples 03:48:54.50–03:53:34.50. TRES=280 as on 4 December.
TRANGE="2015/12/01/03:48:55~2015/12/01/03:53:34"
TRES=280
PAIRS=(84-85 125-126 169-170 187-188)
ST=$HOME/overnight/dec1_paircars_bands.md
MEMFRAC=0.10
WALL=12:00:00
LABEL=quiet
DATEDIR=20151201

log() { echo "- $(date '+%Y-%m-%d %H:%M') $*" | tee -a "$ST"; }
notify() {
  sbatch -M calc-cpu -p cpu-daily --time=00:01:00 -n1 -c1 --mem=50M \
    -J "d1pc: ${*:0:90}" -o /dev/null --mail-type=END --mail-user=$MAIL \
    --wrap true >/dev/null 2>&1 || true
  log "$*"
}

mkdir -p "$HOME/overnight" "$S/logs"
echo "# 1 Dec P-AIRCARS, started $(date '+%Y-%m-%d %H:%M') TRANGE=$TRANGE" >> "$ST"

for pair in "${PAIRS[@]}"; do
  SUNMS=$QN/$SUN/${SUN}_ch${pair}.ms
  CALMS=$QN/$CAL/${CAL}_ch${pair}.ms
  META=$QN/$SUN/${SUN}.metafits
  CALMETA=$QN/$CAL/${CAL}.metafits
  if [[ ! -d $SUNMS || ! -f $META || ! -d $CALMS || ! -f $CALMETA ]]; then
    notify "missing MS or metafits for ch${pair}"
    continue
  fi
  CALDIR=$P/data/${CAL}_ch${pair}
  mkdir -p "$CALDIR"
  if [[ ! -d $CALDIR/$(basename "$CALMS") ]]; then
    cp -a "$CALMS" "$CALMETA" "$CALDIR/"
  fi
  T=$P/out/${SUN}_ch${pair}/${DATEDIR}/${SUN}_target
  if [[ -d $T ]]; then
    ts=$(date +%Y%m%d%H%M)
    for d in "$T"/imagedir_*; do
      [[ -d $d ]] || continue
      mv "$d" "${d}_prev_${ts}" && log "moved $(basename "$d") aside"
    done
  fi
  TAG=${SUN}_ch${pair}
  if ! flock -n "$S/logs/${TAG}.lock" -c true 2>/dev/null; then
    log "$TAG already running, skip start"
    continue
  fi
  # Drop the 16:56 Unsuccessful status so the wait loop cannot treat it as this run.
  if [[ -f $HOME/overnight/${TAG}_${LABEL}.md ]]; then
    mv "$HOME/overnight/${TAG}_${LABEL}.md" \
      "$HOME/overnight/${TAG}_${LABEL}.md.prev_$(date +%Y%m%d%H%M)"
  fi
  notify "starting P-AIRCARS ch${pair} $TRANGE"
  setsid nohup env \
    SUN="$SUN" CAL="$CAL" CALDIR="$CALDIR" DATEDIR="$DATEDIR" \
    SRC_MS="$SUNMS" METAFITS="$META" TAG="$TAG" \
    TRANGE="$TRANGE" TRES="$TRES" LABEL="$LABEL" \
    MEMFRAC="$MEMFRAC" WALL="$WALL" \
    bash "$BIN/burst_series.sh" \
    > "$HOME/overnight/${TAG}_${LABEL}.log" 2>&1 < /dev/null &
  sleep 8
done

# Wait until every band has a Successful or Unsuccessful line.
while :; do
  done_n=0
  fail_n=0
  run_n=0
  for pair in "${PAIRS[@]}"; do
    TAG=${SUN}_ch${pair}
    md=$HOME/overnight/${TAG}_${LABEL}.md
    if grep -q "execution is finished: Successful" "$md" 2>/dev/null; then
      done_n=$((done_n + 1))
    elif grep -q "execution is finished: Unsuccessful\|finished with problems\|P-AIRCARS submission failed" "$md" 2>/dev/null; then
      fail_n=$((fail_n + 1))
    else
      run_n=$((run_n + 1))
    fi
  done
  log "watch: Successful=$done_n Unsuccessful=$fail_n running=$run_n"
  if ((done_n + fail_n == ${#PAIRS[@]})); then
    break
  fi
  sleep 120
done

notify "1 Dec P-AIRCARS finished Successful=$done_n Unsuccessful=$fail_n"
ls -l "$S/analysis/${SUN}_ch"{84-85,125-126,169-170,187-188}_quiet.npz 2>/dev/null || true
