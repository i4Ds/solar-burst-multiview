#!/bin/bash
#SBATCH -M calc-cpu -p cpu-daily -n 1 -c 2 --mem=8G -t 03:00:00 -J qs2013-pcsetup
#SBATCH -o /scratch/andre_csillaghy/qs2013_full/pcsetup_%j.log
# Private P-AIRCARS for the 2013 calibrator test (docs/qs-2013-calibrators.md): the same code as
# the shared `new` install (~/paircars/P-AIRCARS-upstream, branch calculon-upstream) with one
# change, master_flow.py accepts a calibrator up to 1000 days from the target instead of 24 h.
# It gets its own clone of the conda env, so the shared install and the quiet-Sun controller are
# not touched. Local branch qs2013-calmax, never pushed (P-AIRCARS is others' code).
#   sbatch ~/mwa/qs2013/paircars-calmax-setup.sbatch      -> PCSETUP_OK at the end of the log
set -euo pipefail
SRC=~/paircars/P-AIRCARS-upstream
W=~/paircars/P-AIRCARS-qs2013
ENVN=paircars_qs2013_env
cd $SRC
[[ -d $W ]] || git worktree add -b qs2013-calmax $W calculon-upstream
cd $W
F=paircars/pipeline/master_flow.py
if ! grep -q "< 1000 \* 24 \* 3600" $F; then
  sed -i 's/abs(cal_obsid - target_obsid) < 24 \* 3600$/abs(cal_obsid - target_obsid) < 1000 * 24 * 3600/' $F
  sed -i 's/# Only if calibrator is 24 hours apart/# qs2013 test: calibrators up to 1000 days apart (upstream: 24 hours)/' $F
  grep -q "< 1000 \* 24 \* 3600" $F || { echo "patch failed"; exit 1; }
  git -c user.name="qs2013 test" -c user.email="qs2013@localhost" commit -qam \
    "qs2013 test only: accept calibrators up to 1000 days from the target (upstream 24 h)"
fi
git log --oneline -2
git diff calculon-upstream --stat
unset PAIRCARS_ENV; export PAIRCARS_VERSION=new
source ~/paircars/env.sh >/dev/null 2>&1
OLD=$(realpath $CONDA_PREFIX)
NEW=$(dirname $OLD)/$ENVN
[[ -d $NEW ]] || conda create -y -q -n $ENVN --clone paircars_up_env
conda activate $ENVN
[[ $(realpath $CONDA_PREFIX) == $NEW ]] || { echo "env not active: $CONDA_PREFIX"; exit 1; }
# scripts that pip (not conda) put in bin/ still start the old env's python: point them here
# (conda's clone already rewrites most; grep finding nothing is fine)
{ grep -lI "$OLD/bin/python" $NEW/bin/* 2>/dev/null || true; } | xargs -r sed -i "s#$OLD/bin/python#$NEW/bin/python#g"
pip install -q --no-deps --no-build-isolation -e $W
python - <<'E'
import inspect, paircars, paircars.pipeline.master_flow as m
print("paircars from", paircars.__file__)
assert "/P-AIRCARS-qs2013/" in paircars.__file__
assert "1000 * 24 * 3600" in inspect.getsource(m)
E
for s in run-mwa-masterflow run-mwa-paircars; do echo "$s -> $(command -v $s): $(head -1 $(command -v $s))"; done
head -1 $(command -v run-mwa-masterflow) | grep -q "envs/$ENVN/bin/python" || { echo "entry point not in new env"; exit 1; }
{ grep -rlI "envs/paircars_up_env/bin/python" $NEW/bin 2>/dev/null || true; } | head -3 | sed 's/^/still old python: /' 
echo PCSETUP_OK
