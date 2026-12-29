#!/bin/bash
# Production with interference flagging (29 Dec 2026, André: "Run the test").
# One array task per line of the task file ("<sun obsid> <pair>"):
#   1. extract the Sun and calibrator MS of the pair from the NAS tars (as the production extract);
#   2. sun_rfi_flag.py --apply on a copy of the Sun MS: does the reset P-AIRCARS would do,
#      flags only the narrow-band interference channels and writes .reset;
#   3. if it flagged anything: P-AIRCARS with the production recipe, options (with any
#      fix-library override), time range and calibrator, but without --do_forcereset_weightflag,
#      so the flags stay. If nothing was flagged the run would equal production and is skipped.
# The calibrator is treated as in production (fresh copy, no .reset).
# Compared with production's first pass (out/pass1/<tag> if a cross-hand rerun replaced it).
# Own folders: /scratch/$USER/qs-cmp/rfiflag/<sun>_<pair>, P-AIRCARS tag rfiflag_<sun>_ch<pair>.
#   sbatch -M calc-cpu --array=1-N%3 ~/mwa/qs/bin/rfiflag_test.sbatch <taskfile>
#SBATCH --job-name=rfiflag
#SBATCH --partition=cpu-daily
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=24G
#SBATCH --time=23:59:00
#SBATCH --output=/scratch/%u/qs-cmp/rfiflag/logs/%x-%A_%a.out
set -euo pipefail
TASKS=${1:?task file}
read -r SUN PAIR < <(sed -n "${SLURM_ARRAY_TASK_ID}p" "$TASKS")
QS=/scratch/$USER/qs; QS_BIN=$HOME/mwa/qs/bin
B=/scratch/$USER/qs-cmp/rfiflag; R=$B/${SUN}_$PAIR; RAW=$R/raw
mkdir -p "$RAW" "$B/logs"
source "$HOME/mwa/mwa-env.sh" >/dev/null 2>&1 || true
unset PAIRCARS_ENV; export PAIRCARS_VERSION=new
source "$HOME/paircars/env.sh" >/dev/null 2>&1
echo "node $(hostname) job ${SLURM_JOB_ID:-} $(date '+%F %T') sun $SUN pair $PAIR"
status() { echo "$(date '+%F %T') $*" | tee -a "$R/status.txt"; }

# 1. inputs and production settings (as steps.pc_run)
# the extract step prints its commands, so the settings go to a file, not through stdout
PYTHONPATH=$QS_BIN python - "$QS" "$RAW" "$SUN" "$PAIR" "$R/settings.sh" <<'EOF'
import sys, json, shutil
from pathlib import Path
from qs import steps
from qs.common import recipe
qs, raw, sun, pair, settings = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4], Path(sys.argv[5])
cal = steps.day_of(sun).cal or ""
for ob in [sun] + ([cal] if cal else []):
    name = f"{ob}_ch{pair}.ms"
    done = raw / f".done_{name}"     # a cancelled extract leaves a partial MS
    if not done.exists():
        shutil.rmtree(raw / name, ignore_errors=True)
        src = json.loads((qs / ob / "source.json").read_text())
        tar = Path(src["tar"])
        steps._extract(tar, [name + "/"], raw, steps._members(tar, qs / ob / "members.txt"))
        done.touch()
    shutil.copy(qs / ob / "raw" / f"{ob}.metafits", raw)
d = json.loads((qs / sun / "derive.json").read_text()); pv = d["pairs"][pair]
r = recipe()["paircars"]
tres = pv["tres_s"] if r["image_timeres"] == "scan" else r["image_timeres"]
opts = steps._pc_options(qs, sun, f"pc_self@{pair}").replace("--do_forcereset_weightflag", "")
extra = "" if cal else r["no_calibrator_extra"]
settings.write_text(f"CAL='{cal}'; TRANGE='{pv['trange']}'; DATEDIR={d['datedir']}; TRES={tres}; "
                    f"PC_OPTIONS='{' '.join(opts.split())}'; SILENT_MIN={r['silent_min']}; EXTRA='{extra}'\n")
EOF
source "$R/settings.sh"
status "inputs ready, calibrator ${CAL:-none}, options: $PC_OPTIONS"

# 2. find and flag the interference on a copy of the Sun MS
MS=$R/sun/${SUN}_ch$PAIR.ms; mkdir -p "$R/sun"
if [ ! -f "$R/rfi_done" ]; then
  rm -rf "$MS"; cp -a "$RAW/${SUN}_ch$PAIR.ms" "$MS"
  PYTHONPATH=$QS_BIN python "$QS_BIN/sun_rfi_flag.py" "$MS" "$R/rfi" --apply
  touch "$R/rfi_done"
fi
N=$(python -c "import json;print(len(json.load(open('$R/rfi.json'))['flagged']))")
status "interference channels flagged: $N"
if [ "$N" = 0 ]; then status "RESULT no interference found, P-AIRCARS not run"; exit 0; fi

# 3. P-AIRCARS, production recipe without the forced flag reset
CALDIR=""
if [ -n "$CAL" ]; then
  CALDIR=$R/cal; rm -rf "$CALDIR"; mkdir -p "$CALDIR"
  cp -a "$RAW/${CAL}_ch$PAIR.ms" "$RAW/$CAL.metafits" "$CALDIR/"
fi
TAG=rfiflag_${SUN}_ch$PAIR
P=/scratch/$USER/paircars
rm -rf "$P/out/$TAG" "$P/work/$TAG" "$P/data/$TAG"
export NO_NOTIFY=1 SUN CAL CALDIR TRANGE TRES DATEDIR PC_OPTIONS SILENT_MIN EXTRA
export SRC_MS=$MS METAFITS=$RAW/$SUN.metafits TAG LABEL=qs
JD=$R/jobs/${SLURM_JOB_ID:-$$}; mkdir -p "$JD"
cp -p "$QS_BIN/burst_series.sh" "$QS_BIN/paircars_submit.py" "$JD/"
paircars-version || echo "paircars-version exit $?"
status "P-AIRCARS started, tag $TAG"
bash -x "$JD/burst_series.sh" > "$R/burst_series.log" 2>&1 || echo "burst_series.sh exit $?"
RES=$(grep "P-AIRCARS:" "$HOME/overnight/${TAG}_qs.md" | tail -1 || echo "no status file")
NIMG=$(ls "$P/out/$TAG/$DATEDIR/${SUN}_target"/imagedir_*/final_hpcs/*_HPC.fits 2>/dev/null | wc -l)
status "RESULT $RES; $NIMG images"
