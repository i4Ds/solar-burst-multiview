#!/bin/bash
#SBATCH -M calc-cpu -p cpu-daily -n 1 -c 2 --mem=8G -t 23:59:00 -J polskip-ch69
#SBATCH -o /scratch/andre_csillaghy/polfix_test/skip_job_%j.log
# Test of the P-AIRCARS patch "when no disk is detected, mark the polarisation self-cal as skipped
# and apply nothing" (branch polselfcal-skip-nodisk, commit c4a781cbc, worktree ~/paircars/P-AIRCARS-polfix; never pushed,
# P-AIRCARS is others' code). 18 Dec 2024, obs 1418529616, coarse channel 69 (88 MHz): on 28 Dec
# its polarisation self-cal converged (8 rounds) but P-AIRCARS stored nothing (disk not detected).
# Same run as the final one of 28 Dec (pc_xs@69): recipe 2 options of dbbbc48, the same calibrator
# tables (incl. the cross-hand phase corrected on the Sun), 10 s images, 04:00:04-04:02:48.
# Everything goes to its own folders (TAG polfix_1418529616_ch69; the clean-up only touches qs2_*),
# and its own conda env (paircars_polfix_env), so the controller and the finished day are untouched.
# Expect: a .polselfcal_skipped_* marker, no .dcal/.leakage, maps as on 28 Dec.
#   sbatch ~/mwa/polfix/ch69_skip_test.sbatch
# Status: /scratch/andre_csillaghy/polfix_test/status_skip.md (last line RESULT ... or FAILED ...)
set -euo pipefail
T=/scratch/$USER/polfix_test; mkdir -p $T
ST=$T/status_skip.md
log() { echo "- $(date '+%Y-%m-%d %H:%M') $*" | tee -a $ST; }
trap 'log "FAILED at line $LINENO (job $SLURM_JOB_ID)"' ERR
log "job $SLURM_JOB_ID on $(hostname) started"

# ---- 1. private env with the patched clone (as qs2013/paircars-calmax-setup.sbatch)
W=~/paircars/P-AIRCARS-polfix; ENVN=paircars_polfix_env
git -C $W log --oneline -1 | tee -a $ST
unset PAIRCARS_ENV; export PAIRCARS_VERSION=new
set +u; source ~/paircars/env.sh >/dev/null 2>&1; set -u
OLD=$(realpath $CONDA_PREFIX); NEW=$(dirname $OLD)/$ENVN
[[ -d $NEW ]] || conda create -y -q -n $ENVN --clone paircars_up_env
set +u; conda activate $ENVN; set -u
[[ $(realpath $CONDA_PREFIX) == $NEW ]] || { log "FAILED env not active: $CONDA_PREFIX"; exit 1; }
{ grep -lI "$OLD/bin/python" $NEW/bin/* 2>/dev/null || true; } | xargs -r sed -i "s#$OLD/bin/python#$NEW/bin/python#g"
pip install -q --no-deps --no-build-isolation -e $W
python - <<'E'
import inspect, paircars, paircars.pipeline.do_selfcal as m
assert "/P-AIRCARS-polfix/" in m.__file__, m.__file__
assert "skipped_polselfcal" in inspect.getsource(m)
print("paircars from", m.__file__)
E
head -1 $(command -v run-mwa-paircars) | grep -q "envs/$ENVN/bin/python" || { log "FAILED entry point not in $ENVN"; exit 1; }
log "env $ENVN ready (patched P-AIRCARS)"

# ---- 2. data: Sun channel 69 from the tar (the day's raw copies were cleaned up), calibrator copy
SUN=1418529616; CAL=1418503992; C=69; TAG=polskip_${SUN}_ch$C
P=/scratch/$USER/paircars; Q=/scratch/$USER/qs
D=$T/data; mkdir -p $D
if [[ ! -d $D/${SUN}_ch$C.ms ]]; then
  TAR=$(python -c "import json;print(json.load(open('$Q/$SUN/source.json'))['tar'])")
  M=$(grep -m1 -E "(^|/)${SUN}_ch${C}\.ms/?$" $Q/$SUN/members.txt || true)
  [[ -n $M ]] || { log "FAILED ${SUN}_ch$C.ms not in members.txt"; exit 1; }
  log "extracting $M from $TAR"
  tar -xf $TAR -C $D "$M"
  [[ -d $D/${SUN}_ch$C.ms ]] || mv $D/$(dirname "$M")/${SUN}_ch$C.ms $D/
fi
cp -a $Q/$SUN/raw/$SUN.metafits $D/
CD=$T/cal_ch$C
[[ -d $CD/${CAL}_ch$C.ms ]] || { mkdir -p $CD; cp -a $P/data/qs_${CAL}_ch$C/${CAL}_ch$C.ms $P/data/qs_${CAL}_ch$C/$CAL.metafits $CD/; }
log "data ready: $D/${SUN}_ch$C.ms, calibrator $CD"

# ---- 3. the calibrator tables of the 28 Dec run (P-AIRCARS reuses them, as in pc_xs); the
#         target caltables (selfcal_*) stay empty, so the self-calibration runs again
CT=$P/out/$TAG/20241218/calibrators/caltables; mkdir -p $CT
cp -a $P/out/qs2_${SUN}_ch$C/20241218/calibrators/caltables/calibrator_* $CT/
ls $CT | tee -a $ST

# ---- 4. P-AIRCARS, as pc_run starts it (private copy of the run script)
JD=$T/job_$SLURM_JOB_ID; mkdir -p $JD
cp -a ~/mwa/qs/bin/burst_series.sh ~/mwa/qs/bin/paircars_submit.py $JD/
export PAIRCARS_ENV=$ENVN NO_NOTIFY=1 SUN CAL CALDIR=$CD TAG LABEL=qs DATEDIR=20241218 \
  SRC_MS=$D/${SUN}_ch$C.ms METAFITS=$D/$SUN.metafits \
  TRANGE="2024/12/18/04:00:04~2024/12/18/04:02:48" TRES=10 SILENT_MIN=120 EXTRA="" \
  PC_OPTIONS="--do_forcereset_weightflag --pol IQUV --cpu_frac 0.05 --mem_frac 0.10 --cluster --partition cpu-daily --max_worker 1 --walltime 23:59:00 --keep_calibrated_ms"
log "P-AIRCARS starting (TAG $TAG)"
set +e; bash $JD/burst_series.sh; rc=$?; set -e
log "run script rc=$rc; $(grep -h 'P-AIRCARS:' ~/overnight/${TAG}_qs.md | tail -1)"

# ---- 5. what the patch should change
set +e; trap - ERR
TC=$P/out/$TAG/20241218/${SUN}_target/caltables
SL=$(ls -t $P/out/$TAG/logs/*selfcal_target_*.log $P/work/$TAG/20241218/*/logs/selfcal_target_*.log 2>/dev/null | head -1)
log "self-cal log: $SL"
grep -hE "disk is not detected|Total (successful|failed|skipped) polarisation|Polarisation self-calibration skipped|Final polarisation|Self-calibration is done" $SL | sed 's/^.*| /    /' | tee -a $ST
MK=$(find $P/work/$TAG -maxdepth 4 -name ".polselfcal_*" 2>/dev/null)
for f in $MK; do echo "    marker $f: $(cat $f)"; done | tee -a $ST
ls $TC 2>/dev/null | sed 's/^/    table /' | tee -a $ST
NI=$(ls $P/out/$TAG/20241218/${SUN}_target/imagedir_*_qs/final_hpcs/*.fits 2>/dev/null | wc -l)
if echo "$MK" | grep -q polselfcal_skipped && [[ ! -e $TC/selfcal_${SUN}_ch_$C.leakage && ! -e $TC/selfcal_${SUN}_ch_$C.dcal ]]; then
  log "RESULT pass: skipped marker, no polarisation tables applied, $NI images"
else
  log "RESULT fail: no skipped marker, or a .dcal/.leakage table was stored, $NI images"
fi
