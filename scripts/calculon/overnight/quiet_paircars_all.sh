#!/bin/bash
# Parallel P-AIRCARS of remaining quiet-Sun bands. Measurement sets are already
# on scratch (0.5 s Sun and calibrator) or on the NAS (3 December 03:49
# published MS). Does not wait for ASVO. The login-node watchdog restarts a
# band that finishes Unsuccessful, up to MAX_RETRY, so the queue does not stall
# idle between agent sessions.
#
#   setsid nohup bash ~/overnight/bin/quiet_paircars_all.sh \
#     > ~/overnight/quiet_paircars_all.log 2>&1 < /dev/null &
set -uo pipefail
BIN=$HOME/overnight/bin
QN=/scratch/$USER/mwa/quiet_noon
P=/scratch/$USER/paircars
S=/scratch/$USER/overnight
ROHIT=/mnt/nas05/data02/rohit/20151203_MWA/new_ms
D3META=/scratch/$USER/mwa/quiet2015/1133149792/1133149792.metafits
MAIL=andre.csillaghy@fhnw.ch
ST=$HOME/overnight/quiet_paircars_all.md
RETRYF=$S/logs/quiet_paircars_all.retries
MAX_RETRY=2
MEMFRAC=0.10
WALL=12:00:00
TRES=280
LABEL=quiet

mkdir -p "$S/logs" "$HOME/overnight"
: > "$RETRYF"
echo "# quiet-Sun P-AIRCARS parallel, started $(date '+%Y-%m-%d %H:%M')" >> "$ST"

log() { echo "- $(date '+%Y-%m-%d %H:%M') $*" | tee -a "$ST"; }

# tag  sun  cal  pair  src_ms  metafits  cal_ms  cal_meta  trange  datedir
CATALOG=()
add() { CATALOG+=("$*"); }

# 1 December 2015, 03:48–03:53 UT, Cen A.
# Split MS samples 03:48:54.50–03:53:34.50; 03:48:50–03:53:39 was refused.
TR1="2015/12/01/03:48:55~2015/12/01/03:53:34"
for pair in 84-85 125-126 169-170 187-188; do
  add "1132976944_ch${pair}|1132976944|1132966928|${pair}|$QN/1132976944/1132976944_ch${pair}.ms|$QN/1132976944/1132976944.metafits|$QN/1132966928/1132966928_ch${pair}.ms|$QN/1132966928/1132966928.metafits|$TR1|20151201"
done

# 8 December 2015, 03:36–03:41 UT, Cen A. 84-85 already Successful.
TR8="2015/12/08/03:36:48~2015/12/08/03:41:28"
for pair in 169-170 187-188; do
  add "1133581016_ch${pair}|1133581016|1133571896|${pair}|$QN/1133581016/1133581016_ch${pair}.ms|$QN/1133581016/1133581016.metafits|$QN/1133571896/1133571896_ch${pair}.ms|$QN/1133571896/1133571896.metafits|$TR8|20151208"
done

# 4 December 2015, 03:50–03:55 UT, Cen A.
# MS samples run 03:50:06.50–03:54:46.50; 03:54:48 is outside that interval.
TR4="2015/12/04/03:50:07~2015/12/04/03:54:46"
for pair in 84-85 125-126 169-170 187-188; do
  add "1133236216_ch${pair}|1133236216|1133236576|${pair}|$QN/1133236216/1133236216_ch${pair}.ms|$QN/1133236216/1133236216.metafits|$QN/1133236576/1133236576_ch${pair}.ms|$QN/1133236576/1133236576.metafits|$TR4|20151204"
done

# 26 March 2015, 03:46–03:51 UT, 3C444.
TRM="2015/03/26/03:46:08~2015/03/26/03:50:48"
for pair in 84-85 125-126 169-170 187-188; do
  add "1111376776_ch${pair}|1111376776|1111367952|${pair}|$QN/1111376776/1111376776_ch${pair}.ms|$QN/1111376776/1111376776.metafits|$QN/1111367952/1111367952_ch${pair}.ms|$QN/1111367952/1111367952.metafits|$TRM|20150326"
done

# 3 December 2015, 03:49–03:54 UT, published MS, 3C444 already in paircars/data.
TR3="2015/12/03/03:49:44~2015/12/03/03:54:24"
add "1133149792_ch84-85|1133149792|1133161488|84-85|$ROHIT/108MHz/1133149792_084-085.ms|$D3META|$P/data/1133161488_ch84-85/1133161488_ch84-85.ms|$P/data/1133161488_ch84-85/1133161488.metafits|$TR3|20151203"
add "1133149792_ch125-126|1133149792|1133161488|125-126|$ROHIT/161MHz/1133149792_125-126.ms|$D3META|$P/data/1133161488_ch125-126/1133161488_ch125-126.ms|$P/data/1133161488_ch125-126/1133161488.metafits|$TR3|20151203"
add "1133149792_ch169-170|1133149792|1133161488|169-170|$ROHIT/217MHz/1133149792_169-170.ms|$D3META|$P/data/1133161488_ch169-170/1133161488_ch169-170.ms|$P/data/1133161488_ch169-170/1133161488.metafits|$TR3|20151203"
add "1133149792_ch187-188|1133149792|1133161488|187-188|$ROHIT/239MHz/1133149792_187-188.ms|$D3META|$P/data/1133161488_ch187-188/1133161488_ch187-188.ms|$P/data/1133161488_ch187-188/1133161488.metafits|$TR3|20151203"

split_row() {
  IFS='|' read -r TAG SUN CAL PAIR SRC_MS METAFITS CALMS CALMETA TRANGE DATEDIR <<<"$1"
  CALDIR=$P/data/${CAL}_ch${PAIR}
}

is_success() {
  grep -q "execution is finished: Successful" "$HOME/overnight/${1}_quiet.md" 2>/dev/null
}

is_locked() {
  ! flock -n "$S/logs/${1}.lock" -c true 2>/dev/null
}

retry_count() {
  awk -v t="$1" '$1==t {print $2; found=1} END {if (!found) print 0}' "$RETRYF"
}

bump_retry() {
  local tag=$1 n
  n=$(retry_count "$tag")
  n=$((n + 1))
  grep -v "^${tag} " "$RETRYF" > "${RETRYF}.tmp" || true
  echo "$tag $n" >> "${RETRYF}.tmp"
  mv "${RETRYF}.tmp" "$RETRYF"
}

copy_cal() {
  local tag=$1
  split_row "$2"
  mkdir -p "$CALDIR"
  if [[ -d $CALDIR/$(basename "$CALMS") && -f $CALDIR/$(basename "$CALMETA") ]]; then
    return 0
  fi
  if [[ ! -d $CALMS || ! -f $CALMETA ]]; then
    log "$tag missing calibrator $CALMS" >/dev/null
    return 1
  fi
  sbatch -M calc-cpu -p cpu-daily --time=00:30:00 -n1 -c1 --mem=2G \
    -J "copy-cal-$tag" -o "$S/logs/copy-cal-${tag}_%j.log" \
    --wrap "cp -a $CALMS $CALMETA $CALDIR/ && echo COPY_OK" | awk '{print $4}'
}

start_band() {
  local row=$1
  split_row "$row"
  if [[ ! -d $SRC_MS || ! -f $METAFITS ]]; then
    log "$TAG missing Sun MS or metafits"
    return 1
  fi
  if is_locked "$TAG"; then
    log "$TAG already running, skip start"
    return 0
  fi
  log "starting $TAG"
  setsid nohup env \
    SUN="$SUN" CAL="$CAL" CALDIR="$CALDIR" DATEDIR="$DATEDIR" \
    SRC_MS="$SRC_MS" METAFITS="$METAFITS" TAG="$TAG" \
    TRANGE="$TRANGE" TRES="$TRES" LABEL="$LABEL" \
    MEMFRAC="$MEMFRAC" WALL="$WALL" \
    bash "$BIN/burst_series.sh" \
    > "$HOME/overnight/${TAG}_quiet.log" 2>&1 < /dev/null &
}

# --- 1. Calibrator copies in parallel ---------------------------------------
copy_ids=()
for row in "${CATALOG[@]}"; do
  split_row "$row"
  is_success "$TAG" && continue
  cid=$(copy_cal "$TAG" "$row" || true)
  [[ -n ${cid:-} && $cid != *$'\n'* ]] && [[ $cid =~ ^[0-9]+$ ]] && copy_ids+=("$cid")
done
if ((${#copy_ids[@]})); then
  log "calibrator copies ${copy_ids[*]}"
  for j in "${copy_ids[@]}"; do
    while squeue -M calc-cpu -h -j "$j" 2>/dev/null | grep -q .; do sleep 15; done
  done
  log "calibrator copies finished"
fi

# --- 2. Start every remaining band at once ----------------------------------
started=0
for row in "${CATALOG[@]}"; do
  split_row "$row"
  if is_success "$TAG"; then
    log "$TAG already Successful, skip"
    continue
  fi
  start_band "$row"
  started=$((started + 1))
  sleep 8
done
log "submitted $started burst_series processes (plus any already running)"

# --- 3. Watchdog: restart Unsuccessful, stop when every band is done --------
while :; do
  pending=0
  running=0
  done_n=0
  failed=0
  for row in "${CATALOG[@]}"; do
    split_row "$row"
    if is_success "$TAG"; then
      done_n=$((done_n + 1))
      continue
    fi
    if is_locked "$TAG"; then
      running=$((running + 1))
      continue
    fi
    md=$HOME/overnight/${TAG}_quiet.md
    if grep -q "execution is finished: Unsuccessful\|finished with problems\|P-AIRCARS submission failed\|copy failed" "$md" 2>/dev/null; then
      n=$(retry_count "$TAG")
      if ((n < MAX_RETRY)); then
        bump_retry "$TAG"
        log "$TAG Unsuccessful, retry $((n + 1))/$MAX_RETRY"
        start_band "$row"
        running=$((running + 1))
      else
        log "$TAG failed after $MAX_RETRY retries"
        failed=$((failed + 1))
      fi
      continue
    fi
    # Not successful, not locked, no failure line yet: start it.
    start_band "$row"
    pending=$((pending + 1))
  done
  log "watchdog: Successful=$done_n running=$running pending-start=$pending failed=$failed"
  if ((done_n + failed == ${#CATALOG[@]})); then
    log "all catalog bands finished (Successful=$done_n failed=$failed)"
    sbatch -M calc-cpu -p cpu-daily --time=00:01:00 -n1 -c1 --mem=50M \
      -J "quiet-pc-all done S=$done_n F=$failed" -o /dev/null \
      --mail-type=END --mail-user=$MAIL --wrap true >/dev/null 2>&1 || true
    break
  fi
  sleep 120
done
