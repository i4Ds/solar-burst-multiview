#!/bin/bash
# P-AIRCARS image series of one coarse channel from a given MS (e.g. the 2 s
# re-conversion), with its own workdir/outdir so calibration and self-cal are
# redone for that data. Runs detached on the login node:
#   setsid nohup bash ~/overnight/bin/burst_series.sh > ~/overnight/<TAG>.log 2>&1 < /dev/null &
# Environment (defaults: the 2 s ch116 series of the 04:28 burst):
#   SRC_MS    MS to image (copied into the P-AIRCARS data dir)
#   METAFITS  metafits of that obs
#   TAG       name for data/work/out dirs and outputs
#   TRANGE    P-AIRCARS --timerange;  TRES  --image_timeres (s)
#   SUN, CAL  solar and calibrator obsids (default 1348547272, 3C444 1348574416)
#   CALDIR    calibrator MS directory (default /scratch/$USER/paircars/data/<CAL>_all)
#   DATEDIR   observing date as P-AIRCARS names the output folder (default 20220930)
#   EXTRA     further run-mwa-paircars options (e.g. --keep_calibrated_ms)
#   MEMFRAC, WALL  P-AIRCARS --mem_frac and --walltime (0.25 s data: 0.10 and 12:00:00;
#             flagging workers died at 0.05)
#   LABEL     name of this image series; the image folder is renamed imagedir_..._<LABEL>
#             (an existing unlabelled image folder is renamed ..._prev_<date> first)
# Status: ~/overnight/<TAG>_<LABEL>.md; PNG: /scratch/$USER/overnight/analysis/<TAG>_<LABEL>.png
set -uo pipefail
SUN=${SUN:-1348547272}; CAL=${CAL-1348574416}
SRC_MS=${SRC_MS:-/scratch/$USER/mwa/flare20220930_025s/1348547272_ch116.ms}
METAFITS=${METAFITS:-/scratch/$USER/mwa/flare20220930_025s/1348547272.metafits}
TAG=${TAG:-1348547272_2s_ch116}
TRANGE=${TRANGE:-2022/09/30/04:28:20~2022/09/30/04:29:10}
TRES=${TRES:-2}
LABEL=${LABEL:-burst}
MEMFRAC=${MEMFRAC:-0.05}; WALL=${WALL:-06:00:00}
MAIL=andre.csillaghy@fhnw.ch
BIN=$HOME/overnight/bin
P=/scratch/$USER/paircars
S=/scratch/$USER/overnight
CALDIR=${CALDIR:-$P/data/${CAL}_all}
ST=$HOME/overnight/${TAG}_$LABEL.md
log() { echo "- $(date '+%Y-%m-%d %H:%M') $*" | tee -a "$ST"; }
notify() { [[ -n ${NO_NOTIFY:-} ]] || sbatch -M calc-cpu -p cpu-daily --time=00:01:00 -n1 -c1 --mem=50M -J "${TAG}_$LABEL: ${*:0:90}" \
  -o /dev/null --mail-type=END --mail-user=$MAIL --wrap true >/dev/null 2>&1 || true; log "$*"; }
waitjob() { while squeue -M calc-cpu -h -j "$1" 2>/dev/null | grep -q .; do sleep 60; done; }

mkdir -p "$S/logs" "$S/analysis"
# One run per TAG at a time (two starts of the same TAG share work/out dirs).
exec 9>"$S/logs/$TAG.lock"; flock -n 9 || { echo "another burst_series.sh run for $TAG is active"; exit 1; }
SUB=$S/logs/$TAG-$LABEL-$(date +%Y%m%d%H%M%S)-submit.out
echo "# ${TAG}_$LABEL, started $(date '+%Y-%m-%d %H:%M') (src $SRC_MS, $TRANGE, ${TRES} s)" > "$ST"
D=$P/data/$TAG
if [[ ! -d $D/$(basename "$SRC_MS") ]]; then
  j=$(sbatch -M calc-cpu -p cpu-daily --time=00:30:00 -n1 -c1 --mem=2G -J copy-$TAG -o "$S/logs/%x_%j.log" \
      --wrap "mkdir -p $D && cp -a $SRC_MS $METAFITS $D/ && echo COPY_OK" | awk '{print $4}')
  waitjob "$j"
fi
[[ -d $D/$(basename "$SRC_MS") ]] || { notify "copy failed"; exit 1; }
log "data ready in $D"

T=$P/out/$TAG/${DATEDIR:-20220930}/${SUN}_target
for d in "$T"/imagedir_*_w_briggs_0.0; do
  [[ -d $d ]] && mv "$d" "${d}_prev_$(date +%Y%m%d%H%M)" && log "moved existing $d aside"
done
source ~/paircars/env.sh >/dev/null 2>&1
# Watchdog (24 Oct): a Dask worker sometimes segfaults (signal 11) in "Spliting target" and P-AIRCARS
# then hangs until the wall time (1449551392 ch 146/167/173, all on calc-c-005). When the main log
# is silent for SILENT_MIN minutes the jobs are cancelled and P-AIRCARS is started once more.
SILENT_MIN=${SILENT_MIN:-120}
# End of a run: older P-AIRCARS logs "P-AIRCARS execution is finished", upstream since ddd88cb
# "pipeline is successfully executed". Matching only the first made the watchdog restart finished
# runs, and the restart overwrote good images with uncalibrated ones (24 Dec 2026, qs2013 test).
DONE_RE="execution is finished|pipeline is successfully executed"
# From a Slurm job (the quiet-Sun controller) submit through paircars_submit.py: it uses the
# login-node Prefect server and never starts its own (19 Dec 2026; fix library F4).
SUBMIT=run-mwa-paircars
[[ -n ${SLURM_JOB_ID:-} && -f $(dirname "$0")/paircars_submit.py ]] && SUBMIT="python -u $(dirname "$0")/paircars_submit.py"
for try in 1 2; do
  # PC_OPTIONS (set by the quiet-Sun controller from recipe.yaml) replaces the built-in options;
  # an empty CAL runs without calibrator arguments (self-calibration only: EXTRA has --no_basic_cal).
  CALARGS=(); [[ -n $CAL ]] && CALARGS=(--cal_datadir "$CALDIR" --cal_metafits "$CALDIR/${CAL}.metafits")
  OPTS=${PC_OPTIONS:-"--do_forcereset_weightflag --pol I --no_polcal --cpu_frac 0.05 --mem_frac $MEMFRAC --cluster --partition cpu-daily --max_worker 1 --walltime $WALL"}
  # One submission at a time, 5 s apart (19 Dec 2026): P-AIRCARS names a run after the
  # submission time, and two runs started in the same millisecond got the same job id
  # (20261219180447482); runs started together also clashed on the Prefect settings file (F21).
  (
    flock 8
    ARGS=($D --target_metafits $D/$(basename "$METAFITS") "${CALARGS[@]}"
      --workdir $P/work/$TAG --outdir $P/out/$TAG
      --timerange "$TRANGE" --image_timeres "$TRES" $OPTS ${EXTRA:-})
    # the command line stays next to the products: the tests read the run's settings from it,
    # and the work folder (with P-AIRCARS's own copy) goes at the clean-up (24 Dec 2026)
    mkdir -p $P/out/$TAG && printf 'run-mwa-paircars %s\n' "${ARGS[*]@Q}" > $P/out/$TAG/paircars_command.txt
    $SUBMIT "${ARGS[@]}" > "$SUB" 2>&1
    sleep 5
  ) 8>"$HOME/paircars/.submit.lock"
  pid=$(grep -oE "Job ID: [0-9]+" "$SUB" | head -1 | awk '{print $3}')
  # the end of the submission output goes to this script's log, for the fix library
  [[ -n $pid ]] || { tail -5 "$SUB"; notify "P-AIRCARS submission failed"; exit 1; }
  log "P-AIRCARS job $pid submitted (try $try)"
  mlog=$P/work/$TAG/main_paircars_$pid.log
  hung= pd_since=
  until grep -qE "$DONE_RE" "$mlog" 2>/dev/null; do
    squeue -M calc-cpu -h -n "paircars_$pid" | grep -q . || { sleep 120; grep -qE "$DONE_RE" "$mlog" 2>/dev/null || break; }
    # Silence alone is not a hang (1 Jan 2027, bursts run 1416628816 ch 58 and 61): the final
    # imaging at 0.25 s writes thousands of maps for hours without a log line, and a run whose
    # worker waits in the queue (calculon full) logs nothing either. Both runs were cancelled
    # after ~6 h of good work. A run counts as hung only if the log AND the work and out folders have been
    # silent for SILENT_MIN and none of its jobs is waiting in the queue. Both folders: wsclean writes
    # its maps into work/, the later steps (pbcor, helioprojective maps) into out/.
    # A job that waits for more than PENDING_MAX_H (default 24 h) no longer counts as waiting:
    # a bad request or a dead node would otherwise keep the run forever (review, 1 Jan 2027).
    if squeue -M calc-cpu -h -t PD -n "paircars_$pid" | grep -q .; then
      pd_since=${pd_since:-$(date +%s)}
      waiting=$(( $(date +%s) - pd_since < ${PENDING_MAX_H:-24} * 3600 ))
    else
      pd_since=; waiting=0
    fi
    if [[ -f $mlog && -n $(find "$mlog" -mmin +"$SILENT_MIN") ]] \
       && [[ -z $(find "$P/work/$TAG" "$P/out/$TAG" -mmin -"$SILENT_MIN" -type f -print -quit 2>/dev/null) ]] \
       && (( ! waiting )); then
      hung=1; log "P-AIRCARS log silent for $SILENT_MIN min, work and out folders too, no job waiting (hung worker?): cancelling job $pid"
      scancel -M calc-cpu -n "paircars_$pid"; sleep 60; break
    fi
    sleep 120
  done
  # A finished run can leave jobs hanging; cancel them so they are not taken for a crash (24 Dec 2026)
  if grep -qE "$DONE_RE" "$mlog" 2>/dev/null; then
    squeue -M calc-cpu -h -n "paircars_$pid" | grep -q . && { log "run $pid finished; cancelling its leftover jobs"; scancel -M calc-cpu -n "paircars_$pid"; }
    break
  fi
  [[ -z $hung ]] && break
done
res=$(grep -oE "execution is finished: [A-Za-z]+" "$mlog" | tail -1)
# A run stopped at "pipeline is successfully executed" (above) has no "execution is finished" line yet.
# Report it as Successful: steps.py and the overnight scripts look for "execution is finished: Successful"
# (26 Dec 2026: 37 good Phase III runs were marked failed because the line read "pipeline is ...").
[[ -z $res ]] && grep -q "pipeline is successfully executed" "$mlog" 2>/dev/null && \
  res="execution is finished: Successful (pipeline is successfully executed)"
log "P-AIRCARS: ${res:-ended without a result line}"
img=$(ls -d "$T"/imagedir_*_w_briggs_0.0 2>/dev/null | head -1)
# an earlier ${img}_$LABEL (e.g. an empty failed attempt) goes aside first: mv would put the new
# image dir inside it (23 Oct, 1449551392 ch 132)
[[ -n $img && -d ${img}_$LABEL ]] && mv "${img}_$LABEL" "${img}_${LABEL}_prev_$(date +%Y%m%d%H%M)"
[[ -n $img ]] && mv "$img" "${img}_$LABEL" && img="${img}_$LABEL"
# helioprojective maps: final_hpcs/ in P-AIRCARS since ddd88cb (calculon-new), pbcor_hpcs/ before
hpc=$img/final_hpcs; [[ -d $hpc ]] || hpc=$img/pbcor_hpcs
n=$(ls "$hpc"/*.fits 2>/dev/null | wc -l)
log "$n images in $hpc"
if [[ $n -gt 0 ]]; then
  j=$(sbatch -M calc-cpu -p cpu-daily --time=00:30:00 -n1 -c2 --mem=8G -J plot-${TAG}_$LABEL -o "$S/logs/%x_%j.log" \
      --wrap "source \$HOME/mwa/mwa-env.sh; R(){ singularity exec --bind /scratch \$MWA_DEMO_SIF \"\$@\"; }; \
      R python3 $BIN/make_cube.py $hpc $S/analysis/${TAG}_$LABEL.npz && \
      R python3 $BIN/montage.py $S/analysis/${TAG}_$LABEL.npz $S/analysis/${TAG}_$LABEL.png" | awk '{print $4}')
  waitjob "$j"
fi
if [[ -f $S/analysis/${TAG}_$LABEL.png ]]; then notify "done: $n images, PNG in $S/analysis/${TAG}_$LABEL.png"
else notify "finished with problems (${res:-no result}); see ~/overnight/${TAG}_$LABEL.md"; fi
