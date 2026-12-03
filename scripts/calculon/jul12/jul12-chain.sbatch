#!/bin/bash
# 12 July 2014: wait for each calibrator tar (ASVO 1133177 3C444, 1133176 Vir A) to finish
# downloading, extract the four Figure 4 pairs, then submit bandpass -> frames + self-check
# -> mean for that calibrator. Each calibrator goes ahead on its own.
# Status (no Slurm mail on calculon): ~/qs/jul12.md
#   sbatch -M calc-cpu ~/mwa/jul12/jul12-chain.sbatch
#SBATCH --job-name=j12-chain
#SBATCH --partition=cpu-daily
#SBATCH --time=23:59:00
#SBATCH -n1 -c2 --mem=4G
#SBATCH --output=/home2/andre_csillaghy/mwa/logs/%x_%j.log
set -uo pipefail
NAS=/mnt/nas05/data02/MWA_data/data/mwa_data2
QN=/scratch/$USER/mwa/quiet_noon
B=$HOME/mwa/jul12
ST=$HOME/qs/jul12.md
mkdir -p "$HOME/qs"
log() { echo "- $(date '+%Y-%m-%d %H:%M') $*" | tee -a "$ST"; }
jid() { awk '{print $4}'; }

OBS=(1089154616 1089193288)
JOB=(1133177 1133176)
TAG=(3C444 VirA)
ARR=(0-3 4-7)
done_=(0 0)

downloaded() {  # obs job
  local tar=$NAS/${1}_${2}_ms.tar
  [[ -f $tar ]] || return 1
  grep -l "DOWNLOAD_OK" "$HOME"/logs/asvo-dl-retry-*.out 2>/dev/null \
    | xargs -r grep -l "${1}_${2}_ms.tar" | grep -q .
}

log "chain started (Slurm $SLURM_JOB_ID)"
for t in $(seq 1 280); do
  for k in 0 1; do
    ((done_[k])) && continue
    downloaded "${OBS[$k]}" "${JOB[$k]}" || continue
    log "${TAG[$k]} ${OBS[$k]}: tar downloaded, extracting"
    if ! OBS=${OBS[$k]} JOB=${JOB[$k]} W=$QN bash "$HOME/overnight/bin/extract-quiet-4s.sh"; then
      log "${TAG[$k]}: extraction FAILED (see $HOME/mwa/logs/j12-chain_$SLURM_JOB_ID.log)"
      done_[k]=1; continue
    fi
    c=$(sbatch -M calc-cpu --parsable --array="${ARR[$k]}" "$B/jul12-cal.sbatch" | cut -d';' -f1)
    f=$(sbatch -M calc-cpu --parsable --array="${ARR[$k]}" --dependency=afterok:$c "$B/jul12-frames.sbatch" | cut -d';' -f1)
    s=$(sbatch -M calc-cpu --parsable --array="${ARR[$k]}" --dependency=afterok:$c "$B/jul12-selfcheck.sbatch" | cut -d';' -f1)
    m=$(sbatch -M calc-cpu --parsable --array="${ARR[$k]}" --dependency=afterok:$f "$B/jul12-mean.sbatch" | cut -d';' -f1)
    log "${TAG[$k]}: bandpass $c, frames $f, self-check $s, mean $m (logs ~/mwa/logs/j12-*_<id>_<i>.log)"
    done_[k]=1
  done
  ((done_[0] && done_[1])) && { log "chain finished: both calibrators submitted"; exit 0; }
  sleep 300
done
log "chain timed out; downloaded: 3C444=${done_[0]} VirA=${done_[1]}. Resubmit: sbatch -M calc-cpu ~/mwa/jul12/jul12-chain.sbatch"
exit 1
