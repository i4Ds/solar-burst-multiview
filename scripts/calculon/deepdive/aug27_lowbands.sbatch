#!/bin/bash
# Rerun the three lowest pairs of 27 Aug 2014 (1093148224: 62-63, 69-70, 76-77,
# 79-99 MHz) after the calc_uvtaper patch (P-AIRCARS calculon-upstream 48a858694).
# On 21 Dec they crashed in calc_uvtaper (IndexError: no uv bin below 1 %).
# Runs through the pipeline's own steps (qs.run markers), one P-AIRCARS run per pair
# in parallel, then pc_check, pc_qa, figs and cleanup in a dependent job.
# Status: ~/qs/lowbands_1093148224.md (last line LOW_OK / LOW_FAILED).
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -c 2
#SBATCH --mem 8G
#SBATCH --time 02:00:00
#SBATCH -J aug27-low
#SBATCH -o /home2/andre_csillaghy/qs/logs/aug27_lowbands_%j.log
set -uo pipefail
ROOT=/scratch/andre_csillaghy/qs
OBS=1093148224
PAIRS="62-63 69-70 76-77"
BIN=$HOME/mwa/qs/bin
ST=$HOME/qs/lowbands_$OBS.md
LOGS=$HOME/qs/logs
say() { echo "$(date '+%F %T') $*" >> "$ST"; }
echo "# Low bands of $OBS after the calc_uvtaper patch" > "$ST"
say "extract job ${SLURM_JOB_ID}"

source "$HOME/mwa/mwa-env.sh" >/dev/null 2>&1 || true
unset PAIRCARS_ENV
export PAIRCARS_VERSION=new
source "$HOME/paircars/env.sh" >/dev/null 2>&1
export PYTHONPATH=$BIN
cd "$BIN" || { say "LOW_FAILED no bin"; exit 1; }

python - "$ROOT" "$OBS" $PAIRS <<'EOF' >> "$ST" 2>&1 || { say "LOW_FAILED extract"; exit 1; }
import sys
from pathlib import Path
from qs import steps
from qs.common import read_json
root, obs, pairs = Path(sys.argv[1]), sys.argv[2], sys.argv[3:]
tar = Path(read_json(root / obs / "source.json")["tar"])
raw = root / obs / "raw"
mem = steps._members(tar, root / obs / "members.txt")
todo = [f"{obs}_ch{p}.ms/" for p in pairs if not (raw / f"{obs}_ch{p}.ms").exists()]
if todo:
    steps._extract(tar, todo, raw, mem)
for p in pairs:
    print(p, (raw / f"{obs}_ch{p}.ms").exists())
EOF
say "extracted"

DEPS=""
for p in $PAIRS; do
  j=$(sbatch --parsable -M calc-cpu -p cpu-daily -c 1 --mem 4G --time 23:59:00 -J qs-pc_self \
      -o "$LOGS/${OBS}_pc_self_${p}_%j.log" --export=ALL,QS_LOG="$LOGS/${OBS}_pc_self_${p}.log" \
      "$BIN/qs/qs-stage.sbatch" "$ROOT" "$OBS" "pc_self@$p" -- \
      python -m qs.steps pc_run "$ROOT" "$OBS" "$p" self)
  j=${j%%;*}
  say "pc_self@$p job $j"
  DEPS="$DEPS:$j"
done

cat > "$ROOT/$OBS/lowbands_after.sh" <<EOF
#!/bin/bash
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -c 4
#SBATCH --mem 32G
#SBATCH --time 08:00:00
#SBATCH -J aug27-low-qa
#SBATCH -o $LOGS/aug27_lowbands_after_%j.log
source "\$HOME/mwa/mwa-env.sh" >/dev/null 2>&1 || true
unset PAIRCARS_ENV; export PAIRCARS_VERSION=new
source "\$HOME/paircars/env.sh" >/dev/null 2>&1
export PYTHONPATH=$BIN; cd $BIN
for p in $PAIRS; do
  echo "\$(date '+%F %T') pc_self@\$p: \$(ls $ROOT/$OBS/state/ | grep "^pc_self@\$p\.\(ok\|fail\|poor\)")" >> $ST
  if [ -e $ROOT/$OBS/state/pc_self@\$p.ok ]; then
    python -m qs.run $ROOT $OBS pc_check@\$p -- python -m qs.steps pc_check $ROOT $OBS \$p
    python -m qs.run $ROOT $OBS pc_qa@\$p -- python -m qs.steps pc_qa $ROOT $OBS \$p
    echo "\$(date '+%F %T') pc_qa@\$p: \$(ls $ROOT/$OBS/state/ | grep "^pc_qa@\$p\.\(ok\|fail\|poor\|skip\)")" >> $ST
  fi
done
python -m qs.run $ROOT $OBS figs -- python -m qs.figs $ROOT $OBS
python -m qs.run $ROOT $OBS cleanup -- python -m qs.steps cleanup $ROOT $OBS
n=\$(ls $ROOT/$OBS/state/ | grep -c "^pc_self@\(62-63\|69-70\|76-77\)\.ok")
if [ "\$n" = 3 ]; then echo "\$(date '+%F %T') LOW_OK" >> $ST; else echo "\$(date '+%F %T') LOW_FAILED \$n of 3 imaged" >> $ST; fi
EOF
a=$(sbatch --parsable --dependency=afterany$DEPS "$ROOT/$OBS/lowbands_after.sh")
say "after job ${a%%;*} (pc_check, pc_qa, figs, cleanup)"
