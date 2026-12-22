#!/bin/bash
# 1 December 2015 3C444 test: ONE P-AIRCARS run over all 12 pair MSs (24 coarse
# channels) of the Sun 1132976944 at 2 s, calibrator 3C444 1132988648 (07:03 UT,
# +3.3 h) at 2 s. Pattern of ~/mwa/paircars_iquv/iquv_series.sh (watchdog for
# hung Dask workers), but the data dir holds all 12 MSs (P-AIRCARS takes every
# *.ms in it) and each run gets its own copy of the Sun and of 3C444, because
# --do_forcereset_weightflag and the calibrator flagging write into them.
#   POL=I    POLCAL=0 TAG=1132976944_allch_2s_3c444_nopolcal
#   POL=IQUV POLCAL=1 TAG=1132976944_allch_2s_3c444_polcal
#   setsid nohup bash ~/mwa/dec1_3c444/run_allch.sh > ~/mwa/logs/<TAG>.out 2>&1 < /dev/null &
# Status: ~/mwa/dec1_3c444/<TAG>.md
set -uo pipefail
SUN=1132976944; CAL=1132988648
: "${TAG:?}" "${POL:?}" "${POLCAL:?}"
W=/scratch/$USER/test_allch_dec1_3c444
P=/scratch/$USER/paircars
D=$P/data/$TAG; CD=$P/data/${TAG}_cal
# On the 2 s grid of the averaged data (03:48:50 + 2n s). 03:48:55 (from the 0.5 s Cen A runs) lies
# before the first 2 s sample inside the split, and P-AIRCARS imaging refused every channel (22 Dec).
TRANGE=${TRANGE:-2015/12/01/03:48:56~2015/12/01/03:53:34}; TRES=280
MEMFRAC=${MEMFRAC:-0.10}; WALL=${WALL:-23:59:00}; SILENT_MIN=${SILENT_MIN:-120}
ST=$HOME/mwa/dec1_3c444/$TAG.md
log() { echo "- $(date '+%Y-%m-%d %H:%M') $*" | tee -a "$ST"; }
mkdir -p "$P/logs"
exec 9>"$P/logs/$TAG.lock"; flock -n 9 || { echo "another run for $TAG is active"; exit 1; }
echo "# $TAG (pol $POL, polcal $POLCAL), started $(date '+%Y-%m-%d %H:%M')" > "$ST"

# Fresh work and out dirs: P-AIRCARS silently reuses solutions it finds there.
for d in "$P/work/$TAG" "$P/out/$TAG"; do
  [[ -e $d ]] && { log "$d exists; stopping (runs must start fresh)"; exit 1; }
done
for x in $SUN $CAL; do
  [[ -f $W/${x}_2s/PREP_OK ]] || { log "$W/${x}_2s not ready; stopping"; exit 1; }
done
# Copy on a compute node with sbatch --wrap (21 Dec: `srun ... bash -c "..."` failed after 10 s and
# the srun client then hung "queued" for 2 h). COPY_OK marks a complete copy.
if [[ ! -f $D/COPY_OK ]]; then
  j=$(sbatch -M calc-cpu --parsable -p cpu-daily --time=01:30:00 -n1 -c2 --mem=2G -J copy-$TAG \
      -o "$P/logs/%x_%j.log" --wrap "rm -rf $D $CD && mkdir -p $D $CD && \
      cp -a $W/${SUN}_2s/*.ms $W/${SUN}_2s/$SUN.metafits $D/ && \
      cp -a $W/${CAL}_2s/*.ms $W/${CAL}_2s/$CAL.metafits $CD/ && touch $D/COPY_OK" | cut -d';' -f1)
  log "copy job $j"
  while squeue -M calc-cpu -h -j "$j" 2>/dev/null | grep -q .; do sleep 60; done
  [[ -f $D/COPY_OK ]] || { log "copy failed (job $j)"; exit 1; }
fi
log "data: $(ls -d $D/*.ms | wc -l) Sun MSs in $D, $(ls -d $CD/*.ms | wc -l) 3C444 MSs in $CD"

source ~/paircars/env.sh >/dev/null 2>&1
log "P-AIRCARS $PAIRCARS_VERSION ($PAIRCARS_ENV), $(git -C ~/paircars/P-AIRCARS-upstream log --oneline -1)"
python -c "import inspect, paircars.pipeline.basic_cal as b; \
assert 'restore_flag=False' in inspect.getsource(b.run_postcal_flag)" \
  || { log "default P-AIRCARS does not keep the calibrator flags; stopping"; exit 1; }

SUB=$P/logs/$TAG-$(date +%Y%m%d%H%M%S)-submit.out
for try in 1 2; do
  run-mwa-paircars $D --target_metafits $D/$SUN.metafits \
    --cal_datadir $CD --cal_metafits $CD/$CAL.metafits \
    --workdir $P/work/$TAG --outdir $P/out/$TAG \
    --do_forcereset_weightflag --timerange "$TRANGE" --image_timeres $TRES --pol $POL \
    $([[ $POLCAL == 1 ]] || echo --no_polcal) \
    --cpu_frac 0.05 --mem_frac $MEMFRAC --cluster --partition cpu-daily --max_worker 1 --walltime $WALL \
    > "$SUB" 2>&1
  pid=$(grep -oE "Job ID: [0-9]+" "$SUB" | head -1 | awk '{print $3}')
  [[ -n $pid ]] || { log "P-AIRCARS submission failed, see $SUB"; exit 1; }
  log "P-AIRCARS job $pid submitted (try $try); log $P/work/$TAG/main_paircars_$pid.log"
  mlog=$P/work/$TAG/main_paircars_$pid.log
  hung=
  until grep -q "P-AIRCARS execution is finished" "$mlog" 2>/dev/null; do
    squeue -M calc-cpu -h -n "paircars_$pid" | grep -q . || { sleep 120; grep -q "execution is finished" "$mlog" 2>/dev/null || break; }
    if [[ -f $mlog && -n $(find "$mlog" -mmin +"$SILENT_MIN") ]]; then
      hung=1; log "log silent for $SILENT_MIN min (hung worker?): cancelling job $pid"
      scancel -M calc-cpu -n "paircars_$pid"; sleep 60; break
    fi
    sleep 120
  done
  [[ -z $hung ]] && break
  # a second try must also start fresh
  mv "$P/work/$TAG" "$P/work/${TAG}_hung_$pid"; mv "$P/out/$TAG" "$P/out/${TAG}_hung_$pid" 2>/dev/null
done
res=$(grep -oE "execution is finished: [A-Za-z]+" "$mlog" | tail -1)
log "P-AIRCARS: ${res:-ended without a result line}"
for img in "$P/out/$TAG"/20151201/${SUN}_target/imagedir_*; do
  [[ -d $img ]] || continue
  log "$(basename "$img"): $(for s in "$img"/*/; do n=$(ls "$s"*.fits 2>/dev/null | wc -l); \
    [[ $n -gt 0 ]] && echo -n "$(basename "$s") $n, "; done)"
done
log "RUN_DONE"
