#!/bin/bash
# Every noon-catalogue observation that already has visibilities on disk:
# P-AIRCARS where Sun and catalogue calibrator are both present, Cen A
# Briggs maps where the calibrator MS is present. Does not request ASVO.
# 1 December P-AIRCARS is started by dec1_paircars_bands.sh; this driver
# skips a band that is already locked or Successful.
#
#   setsid nohup bash ~/overnight/bin/quiet_all_disk.sh \
#     > ~/overnight/quiet_all_disk.log 2>&1 < /dev/null &
set -uo pipefail
MAIL=andre.csillaghy@fhnw.ch
BIN=$HOME/overnight/bin
QN=/scratch/$USER/mwa/quiet_noon
Q15=/scratch/$USER/mwa/quiet2015
ROHIT=/mnt/nas05/data02/rohit/20151203_MWA/new_ms
P=/scratch/$USER/paircars
S=/scratch/$USER/overnight
ST=$HOME/overnight/quiet_all_disk.md
CODE=${PAPER_CODE:-$HOME/mwa/sharma2020}
MEMFRAC=0.10
WALL=12:00:00
TRES=280
LABEL=quiet

log() { echo "- $(date '+%Y-%m-%d %H:%M') $*" | tee -a "$ST"; }
notify() {
  sbatch -M calc-cpu -p cpu-daily --time=00:01:00 -n1 -c1 --mem=50M \
    -J "alldisk: ${*:0:80}" -o /dev/null --mail-type=END --mail-user=$MAIL \
    --wrap true >/dev/null 2>&1 || true
  log "$*"
}

mkdir -p "$S/logs" "$HOME/overnight"
echo "# quiet-all-disk, started $(date '+%Y-%m-%d %H:%M')" >> "$ST"

is_success() {
  grep -q "execution is finished: Successful" "$HOME/overnight/${1}_quiet.md" 2>/dev/null
}
is_locked() {
  ! flock -n "$S/logs/${1}.lock" -c true 2>/dev/null
}

start_pc() {
  local TAG=$1 SUN=$2 CAL=$3 PAIR=$4 SRC_MS=$5 META=$6 CALMS=$7 CALMETA=$8 TRANGE=$9 DATEDIR=${10}
  local CALDIR=$P/data/${CAL}_ch${PAIR}
  if is_success "$TAG"; then
    log "$TAG already Successful"
    return 0
  fi
  if is_locked "$TAG"; then
    log "$TAG already running"
    return 0
  fi
  if [[ ! -d $SRC_MS || ! -f $META ]]; then
    log "$TAG missing Sun MS or metafits"
    return 1
  fi
  if [[ ! -d $CALMS || ! -f $CALMETA ]]; then
    log "$TAG missing calibrator $CALMS"
    return 1
  fi
  mkdir -p "$CALDIR"
  if [[ ! -d $CALDIR/$(basename "$CALMS") ]]; then
    cp -a "$CALMS" "$CALMETA" "$CALDIR/"
  fi
  notify "starting P-AIRCARS $TAG $TRANGE"
  setsid nohup env \
    SUN="$SUN" CAL="$CAL" CALDIR="$CALDIR" DATEDIR="$DATEDIR" \
    SRC_MS="$SRC_MS" METAFITS="$META" TAG="$TAG" \
    TRANGE="$TRANGE" TRES="$TRES" LABEL="$LABEL" \
    MEMFRAC="$MEMFRAC" WALL="$WALL" \
    bash "$BIN/burst_series.sh" \
    > "$HOME/overnight/${TAG}_${LABEL}.log" 2>&1 < /dev/null &
  sleep 8
}

# --- P-AIRCARS: 3 December noon, published MS, 3C444 already on scratch ----
# MS samples 03:49:37.25–03:54:32.75. Interior window (same class as 1 Dec).
TR3="2015/12/03/03:49:45~2015/12/03/03:54:24"
D3META=$Q15/1133149792/1133149792.metafits
CAL3=1133161488
CAL3META=$Q15/${CAL3}/${CAL3}.metafits
[[ -f $CAL3META ]] || CAL3META=$P/data/${CAL3}_ch84-85/${CAL3}.metafits
declare -A ROHIT_MS=(
  [84-85]="$ROHIT/108MHz/1133149792_084-085.ms"
  [125-126]="$ROHIT/161MHz/1133149792_125-126.ms"
  [169-170]="$ROHIT/217MHz/1133149792_169-170.ms"
  [187-188]="$ROHIT/239MHz/1133149792_187-188.ms"
)
for pair in 84-85 125-126 169-170 187-188; do
  start_pc "1133149792_ch${pair}" 1133149792 "$CAL3" "$pair" \
    "${ROHIT_MS[$pair]}" "$D3META" \
    "$Q15/${CAL3}/${CAL3}_ch${pair}.ms" "$CAL3META" \
    "$TR3" 20151203
done

# 1 December is already running under dec1_paircars_bands.sh (interior window).
# 4 / 8 December and 26 March P-AIRCARS are already Successful.
log "2014 10 s Suns: CASA mean already on scratch; catalogue calibrator MS not on disk, so no P-AIRCARS"
log "1061266152: no visibilities on NAS or scratch"

# --- Cen A 8 December, same NGC 5128 recipe as 1 / 3 / 4 December ----------
CENA_CAL=1133571896
CENA_OUT=$QN/$CENA_CAL/casa_cena
mkdir -p "$CENA_OUT"
BANDS=(108:84-85 162:125-126 217:169-170 240:187-188)
idx=0
for spec in "${BANDS[@]}"; do
  lab=${spec%%:*}
  pair=${spec##*:}
  ms=$QN/$CENA_CAL/${CENA_CAL}_ch${pair}.ms
  if [[ ! -d $ms ]]; then
    log "missing Cen A MS $ms"
    continue
  fi
  if [[ -f $CENA_OUT/${lab}MHz_cena.fits ]]; then
    log "Cen A $lab already has FITS"
    continue
  fi
  notify "Cen A 8 Dec $lab MHz"
  sbatch -M calc-cpu -p cpu-daily --time=01:00:00 -n1 -c4 --mem=16G \
    -J "d8cena-${lab}" -o "$HOME/mwa/logs/d8cena_%j.log" \
    --wrap "source \$HOME/paircars/env.sh >/dev/null 2>&1; \
      python3 $CODE/cena_on_source.py $ms $CENA_OUT/${lab}MHz_cena"
  idx=$((idx + 1))
done

# --- 3C444 26 March, phase centre 3C444 (not NGC 5128) ----------------------
C444=1111367952
C444_OUT=$QN/$C444/casa_3c444
mkdir -p "$C444_OUT"
PHASE_3C444='J2000 22h14m25.75s -17d01m36.0s'
for spec in "${BANDS[@]}"; do
  lab=${spec%%:*}
  pair=${spec##*:}
  ms=$QN/$C444/${C444}_ch${pair}.ms
  if [[ ! -d $ms ]]; then
    log "missing 3C444 MS $ms"
    continue
  fi
  if [[ -f $C444_OUT/${lab}MHz_cena.fits ]]; then
    log "3C444 $lab already has FITS"
    continue
  fi
  notify "3C444 26 Mar $lab MHz"
  sbatch -M calc-cpu -p cpu-daily --time=01:00:00 -n1 -c4 --mem=16G \
    -J "d26c444-${lab}" -o "$HOME/mwa/logs/d26c444_%j.log" \
    --wrap "source \$HOME/paircars/env.sh >/dev/null 2>&1; \
      python3 $BIN/cal_phased.py $ms $C444_OUT/${lab}MHz_cena --phasecenter \"$PHASE_3C444\""
done

notify "submitted disk-resident P-AIRCARS and calibrator snapshots"
log "watch: 1 Dec driver is separate; this driver watches 3 Dec noon P-AIRCARS"

while :; do
  done_n=0
  fail_n=0
  run_n=0
  for pair in 84-85 125-126 169-170 187-188; do
    TAG=1133149792_ch${pair}
    md=$HOME/overnight/${TAG}_${LABEL}.md
    if is_success "$TAG"; then
      done_n=$((done_n + 1))
    elif is_locked "$TAG"; then
      run_n=$((run_n + 1))
    elif grep -q "execution is finished: Unsuccessful\|finished with problems\|P-AIRCARS submission failed" "$md" 2>/dev/null; then
      fail_n=$((fail_n + 1))
    else
      run_n=$((run_n + 1))
    fi
  done
  log "3 Dec noon P-AIRCARS Successful=$done_n Unsuccessful=$fail_n running=$run_n"
  if ((done_n + fail_n == 4)); then
    break
  fi
  sleep 120
done

notify "quiet-all-disk 3 Dec noon P-AIRCARS finished Successful=$done_n Unsuccessful=$fail_n"
ls -l "$S/analysis/1133149792_ch"{84-85,125-126,169-170,187-188}_quiet.npz 2>/dev/null || true
ls -l "$CENA_OUT"/*.fits 2>/dev/null || true
ls -l "$C444_OUT"/*.fits 2>/dev/null || true
