#!/bin/bash
# P-AIRCARS "latest" (i4Ds/P-AIRCARS calculon-latest) against the production
# version "new", on one pair of 27 Aug 2014 (Sun 1093148224, Cen A 1093159024),
# same options and time range as the production run qs2_1093148224_ch<pair>.
# Own folder; the production state and products are not touched.
#   sbatch -M calc-cpu ~/mwa/qs/bin/latest_cmp.sbatch 125-126 [mem_frac]
#SBATCH --job-name=pc-latest-cmp
#SBATCH --partition=cpu-daily
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=23:59:00
#SBATCH --output=/scratch/%u/qs-cmp/latest/logs/cmp-%j.out
set -euo pipefail
PAIR=${1:-125-126}
SUN=1093148224; CAL=1093159024
R=/scratch/$USER/qs-cmp/latest; RAW=$R/raw; mkdir -p "$RAW" "$R/logs"
QS=/scratch/$USER/qs
QS_BIN=$HOME/mwa/qs/bin
source "$HOME/mwa/mwa-env.sh" >/dev/null 2>&1 || true
echo "node $(hostname) job ${SLURM_JOB_ID:-} $(date '+%F %T') pair $PAIR"

# 1. the two MS from the NAS tars (same members as the production extract)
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
    print("EXTRACTED", name, (raw / name).exists())
shutil.copy(qs / sun / "raw" / f"{sun}.metafits", raw)
shutil.copy(qs / cal / "raw" / f"{cal}.metafits", raw)
EOF

# 2. same inputs as pc_run (steps.py), P-AIRCARS version latest
eval "$(PYTHONPATH=$QS_BIN python3 - "$QS" "$SUN" "$PAIR" <<'EOF'
import sys, json
from pathlib import Path
from qs.common import recipe
qs, sun, pair = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
d = json.loads((qs / sun / "derive.json").read_text()); pv = d["pairs"][pair]
r = recipe()["paircars"]
print(f"TRANGE='{pv['trange']}'; DATEDIR={d['datedir']}; TRES={r['image_timeres']}; "
      f"PC_OPTIONS='{' '.join(r['options'].split())}'; SILENT_MIN={r['silent_min']}")
EOF
)"
# Optional 2nd argument: --mem_frac for this run (fix F2: workers killed for memory -> double it).
[ -n "${2:-}" ] && PC_OPTIONS=$(echo "$PC_OPTIONS" | sed "s/--mem_frac [0-9.]*/--mem_frac $2/")
echo "PC_OPTIONS: $PC_OPTIONS"
CALDIR=$R/cal_ch$PAIR; mkdir -p "$CALDIR"
[ -d "$CALDIR/${CAL}_ch$PAIR.ms" ] || cp -a "$RAW/${CAL}_ch$PAIR.ms" "$RAW/$CAL.metafits" "$CALDIR/"
unset PAIRCARS_ENV
export PAIRCARS_VERSION=latest NO_NOTIFY=1 SUN CAL CALDIR TRANGE TRES DATEDIR PC_OPTIONS SILENT_MIN
export SRC_MS=$RAW/${SUN}_ch$PAIR.ms METAFITS=$RAW/$SUN.metafits TAG=cmplatest_${SUN}_ch$PAIR LABEL=qs EXTRA=""
JD=$R/jobs/${SLURM_JOB_ID:-$$}; mkdir -p "$JD"
cp -p "$QS_BIN/burst_series.sh" "$QS_BIN/paircars_submit.py" "$JD/"
( source "$HOME/paircars/env.sh" >/dev/null 2>&1; paircars-version ) || echo "paircars-version exit $?"
bash -x "$JD/burst_series.sh" > "$R/logs/burst_series-${SLURM_JOB_ID:-$$}.log" 2>&1 || echo "burst_series.sh exit $?"
grep "P-AIRCARS:" "$HOME/overnight/${TAG}_qs.md" | tail -1 || echo "no status file"
echo CMP_RUN_DONE
