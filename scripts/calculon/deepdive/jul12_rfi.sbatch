#!/bin/bash
# 12 Jul 2014 (Sun 1089174016, Vir A 1089193288), pair 103-104 (131.84 / 133.12 MHz):
# P-AIRCARS on the Sun MS as it is (ARM=ref) and with the narrow-band interference near
# 132.075 MHz flagged (ARM=flag). Same P-AIRCARS version (recipe), options and time range
# as the production run qs2_1089174016_ch103-104, so only the flags differ.
# Own folder; the production state and products are not touched.
#   sbatch -M calc-cpu ~/mwa/qs/bin/jul12_rfi.sbatch ref
#   sbatch -M calc-cpu ~/mwa/qs/bin/jul12_rfi.sbatch flag
#SBATCH --job-name=jul12-rfi
#SBATCH --partition=cpu-daily
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=24G
#SBATCH --time=23:59:00
#SBATCH --output=/scratch/%u/qs-cmp/jul12rfi/logs/%x-%j.out
set -euo pipefail
ARM=${1:?ref or flag}
PAIR=103-104; SUN=1089174016; CAL=1089193288
R=/scratch/$USER/qs-cmp/jul12rfi; RAW=$R/raw; mkdir -p "$RAW" "$R/logs" "$R/$ARM"
QS=/scratch/$USER/qs
QS_BIN=$HOME/mwa/qs/bin
source "$HOME/mwa/mwa-env.sh" >/dev/null 2>&1 || true
echo "node $(hostname) job ${SLURM_JOB_ID:-} $(date '+%F %T') arm $ARM"

# 1. the two MS from the NAS tars (same members as the production extract); one job at a time
exec 9>"$RAW/.lock"; flock 9
PYTHONPATH=$QS_BIN python3 - "$QS" "$RAW" "$SUN" "$CAL" "$PAIR" <<'EOF'
import sys, json, shutil
from pathlib import Path
from qs import steps
qs, raw, sun, cal, pair = Path(sys.argv[1]), Path(sys.argv[2]), *sys.argv[3:]
for ob in (sun, cal):
    src = json.loads((qs / ob / "source.json").read_text())
    tar = Path(src["tar"])
    mem = steps._members(tar, qs / ob / "members.txt")
    name = f"{ob}_ch{pair}.ms"
    if not (raw / name).exists():
        steps._extract(tar, [name + "/"], raw, mem)
    print("EXTRACTED", name, tar.name, (raw / name).exists())
for ob in (sun, cal):
    shutil.copy(qs / ob / "raw" / f"{ob}.metafits", raw)
EOF
flock -u 9

# 2. own copy of the Sun MS per arm; flag the interference in the flag arm
MS=$R/$ARM/${SUN}_ch$PAIR.ms
[ -d "$MS" ] || cp -a "$RAW/${SUN}_ch$PAIR.ms" "$MS"
APPLY=""; [ "$ARM" = flag ] && APPLY=--apply

# 3. same inputs as pc_run (steps.py)
eval "$(PYTHONPATH=$QS_BIN python3 - "$QS" "$SUN" "$PAIR" <<'EOF'
import sys, json
from pathlib import Path
from qs.common import recipe
qs, sun, pair = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
d = json.loads((qs / sun / "derive.json").read_text()); pv = d["pairs"][pair]
r = recipe()["paircars"]
tres = pv["tres_s"] if r["image_timeres"] == "scan" else r["image_timeres"]
print(f"TRANGE='{pv['trange']}'; DATEDIR={d['datedir']}; TRES={tres}; "
      f"PC_OPTIONS='{' '.join(r['options'].split())}'; SILENT_MIN={r['silent_min']}; "
      f"PCV={r.get('version', 'new')}")
EOF
)"
# casacore and matplotlib come from the P-AIRCARS env, as in qs-stage.sbatch
[ -f "$R/$ARM/rfi_done" ] || ( unset PAIRCARS_ENV; export PAIRCARS_VERSION=$PCV; source "$HOME/paircars/env.sh" >/dev/null 2>&1;
  PYTHONPATH=$QS_BIN python "$QS_BIN/sun_rfi_flag.py" "$MS" "$R/$ARM/rfi" $APPLY ) && touch "$R/$ARM/rfi_done"
[ -f "$R/$ARM/rfi_done" ] || { echo RFI_STEP_FAILED; exit 1; }
CALDIR=$R/$ARM/cal; mkdir -p "$CALDIR"
# The recipe's --do_forcereset_weightflag clears every flag even with the .reset marker
# (3 Dec 2015 deep dive, B4). sun_rfi_flag.py --apply already did that reset and then flagged
# only the bad channels, so the flag arm runs without the option (29 Dec 2026: the first
# flag run lost its two flags this way and came out identical to ref).
[ "$ARM" = flag ] && PC_OPTIONS=$(echo "$PC_OPTIONS" | sed 's/--do_forcereset_weightflag//; s/  */ /g')
[ -d "$CALDIR/${CAL}_ch$PAIR.ms" ] || cp -a "$RAW/${CAL}_ch$PAIR.ms" "$RAW/$CAL.metafits" "$CALDIR/"
unset PAIRCARS_ENV
export PAIRCARS_VERSION=$PCV NO_NOTIFY=1 SUN CAL CALDIR TRANGE TRES DATEDIR PC_OPTIONS SILENT_MIN
export SRC_MS=$MS METAFITS=$RAW/$SUN.metafits TAG=jul12rfi${ARM}_${SUN}_ch$PAIR LABEL=qs EXTRA=""
JD=$R/jobs/${SLURM_JOB_ID:-$$}; mkdir -p "$JD"
cp -p "$QS_BIN/burst_series.sh" "$QS_BIN/paircars_submit.py" "$JD/"
( source "$HOME/paircars/env.sh" >/dev/null 2>&1; paircars-version ) || echo "paircars-version exit $?"
bash -x "$JD/burst_series.sh" > "$R/logs/burst_series-${SLURM_JOB_ID:-$$}.log" 2>&1 || echo "burst_series.sh exit $?"
grep "P-AIRCARS:" "$HOME/overnight/${TAG}_qs.md" | tail -1 || echo "no status file"
echo JUL12_RFI_DONE $ARM
