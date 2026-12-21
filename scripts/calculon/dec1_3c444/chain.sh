#!/bin/bash
# 1 December 2015 3C444 test, whole chain (André, 21 Dec 2026: "run both").
#  1. prep the Sun 1132976944 now (NAS tar 1131375: 0.5 s, 160 kHz, no AOFlagger) -> 2 s
#  2. wait for the ASVO download of 3C444 1132988648 (job 1152352, not ours) to finish, prep it -> 2 s
#  3. start both P-AIRCARS runs (Stokes I no polcal; IQUV with polcal) side by side
# Detached on the login node:
#   setsid nohup bash ~/mwa/dec1_3c444/chain.sh > ~/mwa/logs/dec1_3c444_chain.out 2>&1 < /dev/null &
# Status: ~/mwa/dec1_3c444/status.md
set -uo pipefail
SUN=1132976944; CAL=1132988648
NAS=/mnt/nas05/data02/MWA_data/data/mwa_data2
W=/scratch/$USER/test_allch_dec1_3c444
B=$HOME/mwa/dec1_3c444
ST=$B/status.md
log() { echo "- $(date '+%Y-%m-%d %H:%M') $*" | tee -a "$ST"; }
waitjob() { while squeue -M calc-cpu -h -j "$1" 2>/dev/null | grep -q .; do sleep 120; done; }
exec 9>"$B/.chain.lock"; flock -n 9 || { echo "chain already running"; exit 1; }
mkdir -p "$W"

if [[ ! -f $W/${SUN}_2s/PREP_OK ]]; then
  js=$(sbatch -M calc-cpu --parsable --export=ALL,OBS=$SUN,TAR=$NAS/${SUN}_1131375_ms.tar "$B/prep.sbatch" | cut -d';' -f1)
  log "Sun prep submitted as $js"
fi

# 3C444: the tar is complete when it exists and no running asvo-dl job is still on this obsid.
dl_running() {
  local id
  for id in $(squeue -M calc-cpu -h -u "$USER" -n asvo-dl -o %i 2>/dev/null); do
    grep -qs "$CAL" "$HOME/mwa/logs/asvo-dl-$id.out" && return 0
  done
  return 1
}
log "waiting for the 3C444 $CAL tar in $NAS"
until ls $NAS/${CAL}_*_ms.tar >/dev/null 2>&1 && ! dl_running; do sleep 600; done
CTAR=$(ls -t $NAS/${CAL}_*_ms.tar | head -1)
log "3C444 tar: $CTAR ($(du -h --apparent-size "$CTAR" | cut -f1))"
if [[ ! -f $W/${CAL}_2s/PREP_OK ]]; then
  jc=$(sbatch -M calc-cpu --parsable --export=ALL,OBS=$CAL,TAR=$CTAR "$B/prep.sbatch" | cut -d';' -f1)
  log "3C444 prep submitted as $jc"
fi
[[ -n ${js:-} ]] && waitjob "$js"
[[ -n ${jc:-} ]] && waitjob "$jc"
for x in $SUN $CAL; do
  [[ -f $W/${x}_2s/PREP_OK ]] || { log "prep of $x did not finish; stopping"; exit 1; }
done

TAG=${SUN}_allch_2s_3c444_nopolcal POL=I POLCAL=0 bash "$B/run_allch.sh" > "$HOME/mwa/logs/${SUN}_allch_2s_3c444_nopolcal.out" 2>&1 &
sleep 60
TAG=${SUN}_allch_2s_3c444_polcal POL=IQUV POLCAL=1 bash "$B/run_allch.sh" > "$HOME/mwa/logs/${SUN}_allch_2s_3c444_polcal.out" 2>&1 &
log "both P-AIRCARS runs started"
wait
log "CHAIN_DONE"
