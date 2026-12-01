#!/bin/bash
# Walk the 2013–2015 noon catalogue, one observation after the next, until
# morning. If visibilities are already on NAS or scratch, use them. If not,
# request a 10 s Sun conversion (4 s calibrator) from ASVO, download to
# mwa_data2, extract the four Figure 4 pairs, CASA SuperUniform + Haslam
# mean, then P-AIRCARS when the catalogue calibrator is on disk.
# Does not stop after a failed day. Does not re-request a tar that is already
# on disk (except a stub smaller than 50 MB).
#
#   setsid nohup bash ~/overnight/bin/catalogue_night.sh \
#     > ~/overnight/catalogue_night.log 2>&1 < /dev/null &
set -uo pipefail
MAIL=andre.csillaghy@fhnw.ch
BIN=$HOME/overnight/bin
CSV=$HOME/overnight/quiet_noon_2013_2015.csv
QN=/scratch/$USER/mwa/quiet_noon
NAS=/mnt/nas05/data02/MWA_data/data/mwa_data2
P=/scratch/$USER/paircars
S=/scratch/$USER/overnight
ST=$HOME/overnight/catalogue_night.md
CODE=${PAPER_CODE:-$HOME/mwa/sharma2020}
DL=$HOME/mwa/asvo-download-retry.sbatch
FRAMES=$CODE/quiet-catalogue-frames.sbatch
MEAN=$CODE/quiet-catalogue-mean.sbatch
SUN_PARAMS='output=ms,avg_time_res=10,avg_freq_res=160,flag_edge_width=80,no_rfi=true'
CAL_PARAMS='output=ms,avg_time_res=4,avg_freq_res=160,flag_edge_width=80,no_rfi=true'
MEMFRAC=0.10
WALL=12:00:00
LABEL=quiet

log() { echo "- $(date '+%Y-%m-%d %H:%M') $*" | tee -a "$ST" >/dev/stderr; }
notify() {
  sbatch -M calc-cpu -p cpu-daily --time=00:01:00 -n1 -c1 --mem=50M \
    -J "night: ${*:0:80}" -o /dev/null --mail-type=END --mail-user=$MAIL \
    --wrap true >/dev/null 2>&1 || true
  log "$*"
}
waitjob() { while squeue -M calc-cpu -h -j "$1" 2>/dev/null | grep -q .; do sleep 30; done; }
jid() { awk '{print $4}'; }

mkdir -p "$QN" "$S/logs" "$HOME/overnight" "$HOME/mwa/logs"
echo "# catalogue night, started $(date '+%Y-%m-%d %H:%M')" >> "$ST"
[[ -f $CSV ]] || { notify "missing $CSV"; exit 1; }

good_tar() {
  local oid=$1 t
  for t in "$NAS"/${oid}_*_ms.tar; do
    [[ -f $t ]] || continue
    local sz
    sz=$(stat -c %s "$t" 2>/dev/null || echo 0)
    if ((sz > 50000000)); then
      echo "$t"
      return 0
    fi
  done
  return 1
}

n_pairs() {
  local oid=$1
  local d=$QN/$oid
  local n=0 pr
  for pr in 84-85 125-126 169-170 187-188; do
    [[ -d $d/${oid}_ch${pr}.ms ]] && n=$((n + 1))
  done
  echo "$n"
}

mean_ok() {
  local d=$QN/$1/mean_tb
  [[ -d $d ]] || return 1
  local n
  n=$(ls "$d"/*MHz_tb.npz 2>/dev/null | wc -l)
  ((n >= 4))
}

pc_ok() {
  local oid=$1 pr
  for pr in 84-85 125-126 169-170 187-188; do
    grep -q "execution is finished: Successful" \
      "$HOME/overnight/${oid}_ch${pr}_quiet.md" 2>/dev/null || return 1
  done
  return 0
}

submit_asvo() {
  local obs=$1 params=$2
  local wrap logf asvo j
  asvo=$(grep -hE "Submitted ${obs} as MWA ASVO job ID [0-9]+|Job already running or complete. Job Id: [0-9]+" \
    "$HOME"/mwa/logs/asvo-sub-${obs}_*.log 2>/dev/null \
    | grep -oE '(job ID|Job Id:) [0-9]+' | grep -oE '[0-9]+$' | tail -1 || true)
  if [[ -n ${asvo:-} ]]; then
    log "reuse ASVO job $asvo for $obs"
    echo "$asvo"
    return 0
  fi
  wrap="source \$HOME/mwa/mwa-env.sh; export MWA_ASVO_API_KEY=\$(<\$HOME/.config/mwa_asvo/api_key); singularity exec -B /mnt/nas05/data02 \$MWA_DEMO_SIF giant-squid submit-conv -p '$params' $obs"
  j=$(sbatch -M calc-cpu -p cpu-daily --time=00:20:00 -n1 -c1 --mem=2G \
    -J "asvo-sub-$obs" -o "$HOME/mwa/logs/asvo-sub-${obs}_%j.log" \
    --wrap "$wrap" | jid)
  log "ASVO submit job $j for $obs"
  waitjob "$j"
  logf=$(ls -t "$HOME/mwa/logs/asvo-sub-${obs}_"*.log 2>/dev/null | head -1)
  asvo=$(grep -oE 'job ID [0-9]+' "$logf" 2>/dev/null | tail -1 | awk '{print $3}')
  [[ -n ${asvo:-} ]] || { log "ASVO submit produced no job id for $obs (see $logf)"; return 1; }
  echo "$asvo"
}

wait_ready_download() {
  local obs=$1 asvo=$2
  local j tar
  asvo=$(echo "$asvo" | grep -oE '[0-9]+' | tail -1)
  [[ -n $asvo ]] || { log "bad ASVO id for $obs"; return 1; }
  j=$(sbatch -M calc-cpu --export=ALL,SUNJOB="$asvo",SUNOBS="$obs" \
    "$HOME/mwa/sharma2020/quiet-4s-asvo-watch.sbatch" | jid)
  log "ASVO watch $j for $obs job $asvo"
  waitjob "$j"
  tar=$(good_tar "$obs" || true)
  if [[ -z ${tar:-} ]]; then
    # download may still be running
    local i
    for i in $(seq 1 480); do
      tar=$(good_tar "$obs" || true)
      [[ -n ${tar:-} ]] && break
      sleep 60
    done
  fi
  [[ -n ${tar:-} ]] || { log "tar never arrived for $obs ASVO $asvo"; return 1; }
  echo "$tar"
}

extract_ms() {
  local obs=$1
  local np tar job j
  np=$(n_pairs "$obs")
  ((np == 4)) && return 0
  tar=$(good_tar "$obs" || true)
  [[ -n ${tar:-} ]] || return 1
  job=$(basename "$tar" | sed -n "s/^${obs}_\\([0-9]*\\)_ms\\.tar$/\\1/p")
  [[ -n $job ]] || return 1
  j=$(sbatch -M calc-cpu -p cpu-daily --time=02:00:00 -n1 -c1 --mem=4G \
    -J "extract-$obs" -o "$HOME/mwa/logs/extract-${obs}_%j.log" \
    --wrap "OBS=$obs JOB=$job W=$QN bash $BIN/extract-quiet-4s.sh" | jid)
  log "extract $obs job $j"
  waitjob "$j"
  np=$(n_pairs "$obs")
  (( np == 4 ))
}

ms_interval() {
  source "$HOME/paircars/env.sh" >/dev/null 2>&1
  python - "$QN/$1/$1_ch84-85.ms" <<'PY'
import sys
from casacore.tables import table
t=table(sys.argv[1], ack=False)
iv=t.getcol("INTERVAL")
print(float(sorted(set(iv.round(3)))[0]))
t.close()
PY
}

ms_trange() {
  source "$HOME/paircars/env.sh" >/dev/null 2>&1
  python - "$QN/$1/$1_ch84-85.ms" <<'PY'
import sys
from datetime import datetime, timezone, timedelta
from casacore.tables import table
t=table(sys.argv[1], ack=False)
tm=t.getcol("TIME")
epoch=datetime(1858,11,17,tzinfo=timezone.utc)
t0=epoch+timedelta(seconds=float(tm.min())+5.0)
t1=epoch+timedelta(seconds=float(tm.max())-5.0)
print(t0.strftime("%Y/%m/%d/%H:%M:%S")+"~"+t1.strftime("%Y/%m/%d/%H:%M:%S"))
t.close()
PY
}

run_casa() {
  local obs=$1 start=$2 dur=$3
  mean_ok "$obs" && { log "$obs CASA mean already on scratch"; return 0; }
  local int_s=10
  int_s=$(ms_interval "$obs" 2>/dev/null || echo 10)
  int_s=${int_s%.*}
  [[ -n $int_s ]] || int_s=10
  local mid
  mid=$(python3 - "$start" "$dur" <<'PY'
from datetime import datetime, timedelta
import sys
t0=datetime.strptime(sys.argv[1], "%Y-%m-%dT%H:%M:%S")
mid=t0+timedelta(seconds=int(float(sys.argv[2])/2))
print(mid.strftime("%Y-%m-%dT%H:%M:%S"))
PY
)
  local j
  j=$(sbatch -M calc-cpu --export=ALL,SUN_OBS="$obs",INT_S="$int_s",PAPER_CODE="$CODE" \
    "$FRAMES" | jid)
  log "CASA frames $obs job $j INT_S=$int_s"
  waitjob "$j"
  j=$(sbatch -M calc-cpu --export=ALL,SUN_OBS="$obs",TIME="$mid",PAPER_CODE="$CODE" \
    "$MEAN" | jid)
  log "CASA mean $obs job $j TIME=$mid"
  waitjob "$j"
  mean_ok "$obs" || { log "CASA mean failed for $obs"; return 1; }
  log "$obs CASA mean OK"
}

run_pc() {
  local sun=$1 cal=$2 start=$3 dur=$4
  pc_ok "$sun" && { log "$sun P-AIRCARS already Successful"; return 0; }
  local locked=0 pr
  for pr in 84-85 125-126 169-170 187-188; do
    flock -n "$S/logs/${sun}_ch${pr}.lock" -c true 2>/dev/null || locked=$((locked + 1))
  done
  if ((locked >= 1)); then
    log "$sun P-AIRCARS already running ($locked bands); leave that driver"
    return 0
  fi
  local pair trange datedir tres
  trange=$(ms_trange "$sun") || return 1
  datedir=$(echo "$start" | cut -c1-10 | tr -d '-')
  tres=280
  if (( dur < 280 )); then tres=$((dur - 16)); fi
  ((tres < 60)) && tres=60
  for pair in 84-85 125-126 169-170 187-188; do
    local TAG=${sun}_ch${pair}
    if grep -q "execution is finished: Successful" "$HOME/overnight/${TAG}_quiet.md" 2>/dev/null; then
      continue
    fi
    if ! flock -n "$S/logs/${TAG}.lock" -c true 2>/dev/null; then
      log "$TAG already running"
      continue
    fi
    local CALDIR=$P/data/${cal}_ch${pair}
    mkdir -p "$CALDIR"
    if [[ ! -d $CALDIR/${cal}_ch${pair}.ms ]]; then
      cp -a "$QN/$cal/${cal}_ch${pair}.ms" "$QN/$cal/${cal}.metafits" "$CALDIR/" 2>/dev/null || true
    fi
    notify "P-AIRCARS $TAG $trange"
    setsid nohup env \
      SUN="$sun" CAL="$cal" CALDIR="$CALDIR" DATEDIR="$datedir" \
      SRC_MS="$QN/$sun/${sun}_ch${pair}.ms" METAFITS="$QN/$sun/${sun}.metafits" \
      TAG="$TAG" TRANGE="$trange" TRES="$tres" LABEL="$LABEL" \
      MEMFRAC="$MEMFRAC" WALL="$WALL" \
      bash "$BIN/burst_series.sh" \
      > "$HOME/overnight/${TAG}_${LABEL}.log" 2>&1 < /dev/null &
    sleep 8
  done
  local i
  for i in $(seq 1 360); do
    pc_ok "$sun" && return 0
    local running=0 pr
    for pr in 84-85 125-126 169-170 187-188; do
      flock -n "$S/logs/${sun}_ch${pr}.lock" -c true 2>/dev/null || running=$((running + 1))
    done
    ((running == 0)) && break
    sleep 60
  done
  pc_ok "$sun" || { log "$sun P-AIRCARS unfinished"; return 1; }
}

obtain() {
  local obs=$1 kind=$2
  local np
  np=$(n_pairs "$obs")
  if (( np == 4 )); then
    return 0
  fi
  if good_tar "$obs" >/dev/null; then
    extract_ms "$obs" && return 0
  fi
  local params=$SUN_PARAMS
  [[ $kind == cal ]] && params=$CAL_PARAMS
  notify "ASVO $kind $obs $params"
  local asvo
  asvo=$(submit_asvo "$obs" "$params") || return 1
  wait_ready_download "$obs" "$asvo" >/dev/null || return 1
  extract_ms "$obs"
}

# --- work list: one line per catalogue Sun that still needs imaging ----------
WORK=$S/logs/catalogue_night.work
python3 - "$CSV" "$QN" "$NAS" "$WORK" <<'PY'
import csv, os, sys
from pathlib import Path
csv_path, qn, nas, out = sys.argv[1:5]
qn, nas = Path(qn), Path(nas)
NEED = {84, 85, 125, 126, 169, 170, 187, 188}
PAIRS = ["84-85", "125-126", "169-170", "187-188"]

def n_pairs(oid):
    d = qn / oid
    return sum(1 for pr in PAIRS if (d / f"{oid}_ch{pr}.ms").is_dir())

def mean_ok(oid):
    d = qn / oid / "mean_tb"
    return d.is_dir() and len(list(d.glob("*MHz_tb.npz"))) >= 4

def tar_ok(oid):
    for t in nas.glob(f"{oid}_*_ms.tar"):
        if t.stat().st_size > 50_000_000:
            return True
    return False

def pc_ok(oid):
    home = Path.home() / "overnight"
    for pr in PAIRS:
        md = home / f"{oid}_ch{pr}_quiet.md"
        if not md.is_file() or "execution is finished: Successful" not in md.read_text(errors="ignore"):
            return False
    return True

rows = list(csv.DictReader(open(csv_path)))
n_skip_ch = n_done = n_work = 0
with open(out, "w") as f:
    for r in rows:
        oid = r["obs_id"]
        ch = {int(x) for x in r["channel_numbers_csv"].split(",") if x.strip()}
        date = r["starttime_utc"][:10]
        start = r["starttime_utc"].replace(".000Z", "").replace("Z", "")
        dur = int(float(r["duration"]))
        cal = ""
        if r.get("cal_obs_id"):
            try:
                cal = str(int(float(r["cal_obs_id"])))
            except ValueError:
                cal = ""
        if not NEED <= ch:
            n_skip_ch += 1
            continue
        has_mean = mean_ok(oid)
        has_pc = pc_ok(oid) if cal else True
        if has_mean and has_pc:
            n_done += 1
            continue
        n_work += 1
        f.write(
            f"{oid}\t{date}\t{start}\t{dur}\t{cal or '-'}\t"
            f"{int(has_mean)}\t{int(n_pairs(oid)==4 or tar_ok(oid))}\t"
            f"{int(bool(cal) and (n_pairs(cal)==4 or tar_ok(cal)))}\n"
        )
print(f"work={n_work} already_done={n_done} skip_wrong_channels={n_skip_ch}", file=sys.stderr)
PY
log "work list $(wc -l < "$WORK") days; $(cat "$S/logs/catalogue_night.work" | wc -l)"

while IFS=$'\t' read -r OBS DATE START DUR CAL HAS_MEAN HAS_SUN HAS_CAL; do
  [[ -n $OBS ]] || continue
  notify "begin $DATE $OBS dur=${DUR}s cal=$CAL mean=$HAS_MEAN"
  if ! obtain "$OBS" sun; then
    notify "FAILED obtain Sun $OBS; next day"
    continue
  fi
  if ! run_casa "$OBS" "$START" "$DUR"; then
    notify "FAILED CASA $OBS; next day"
    continue
  fi
  if [[ $CAL != - && -n $CAL ]]; then
    if ! obtain "$CAL" cal; then
      notify "FAILED obtain cal $CAL for $OBS; CASA kept, no P-AIRCARS"
      continue
    fi
    run_pc "$OBS" "$CAL" "$START" "$DUR" || notify "P-AIRCARS failed $OBS (CASA kept)"
  else
    log "$OBS no catalogue calibrator; CASA only"
  fi
  notify "finished $DATE $OBS"
done < "$WORK"

notify "catalogue night exhausted the work list"
wc -l "$WORK" | tee -a "$ST"
