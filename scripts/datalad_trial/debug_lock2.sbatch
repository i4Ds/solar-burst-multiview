#!/bin/bash
#SBATCH -M calc-cpu
#SBATCH -p cpu-daily
#SBATCH -n 1 -c 4 --mem=24G --time=00:30:00
#SBATCH -J datalad-lock2
#SBATCH -o /scratch/andre_csillaghy/datalad_trial/logs/debug_lock2-%j.out
# Can the container recreate the lock files (python-casacore or taql), so WSClean then runs?
T=/scratch/andre_csillaghy/datalad_trial; D=$T/quiet2015
SIF=$(readlink -f $D/containers/mwa-demo_cuda12.5.1.sif)
S() { singularity exec --env OPENBLAS_NUM_THREADS=1 -B /scratch $SIF "$@"; }
M=$T/dbg/nolock.ms; find $M -name table.lock -delete
S python3 -c "import casacore.tables" && echo has_python_casacore || echo no_python_casacore
S which taql showtableinfo 2>&1
S python3 - $M <<'PY' && echo relock_py_ok
import sys, os
from casacore.tables import table
ms = sys.argv[1]
t = table(ms, readonly=True, ack=False)
for k in t.getkeywords().values():
    if isinstance(k, str) and k.startswith("Table: "):
        table(k[7:], readonly=True, ack=False).close()
t.close()
PY
find $M -name table.lock | wc -l
S wsclean -name $T/dbg/img_relock -size 512 512 -scale 1amin -weight briggs 0 -niter 2000 -mgain 0.85 \
  -auto-threshold 3 -no-update-model-required -j 4 $M > $T/dbg/img_relock.log 2>&1; echo "relock exit=$?"
date -Is > $T/status/lock2.done
