#!/bin/bash
# P-AIRCARS "latest": upstream master plus our fixes not yet merged, branch
# calculon-latest of https://github.com/i4Ds/P-AIRCARS, editable install in its
# own env next to old/new (docs/calculon-paircars.md).
#   sbatch -M calc-cpu ~/paircars/install/paircars-latest-install.sbatch
# Runs on calc-cpu (has network), so the clone and the dependency builds stay off
# the login node. Writes LATEST_INSTALL_OK at the end of its log.
#SBATCH --job-name=paircars-latest
#SBATCH --partition=cpu-daily
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=8G
#SBATCH --time=02:00:00
#SBATCH --output=/scratch/%u/paircars/logs/latest-install-%j.out

set -euo pipefail
export PYTHONNOUSERSITE=1
unset PYTHONPATH
export TMPDIR="/scratch/$USER/paircars/tmp"
mkdir -p "$TMPDIR"
# shellcheck disable=SC1091
source "$HOME/paircars/miniforge3/etc/profile.d/conda.sh"

SRC="$HOME/paircars/P-AIRCARS-latest"
ENV=paircars_latest_env
if [ ! -d "$SRC/.git" ]; then
  # objects shared with the existing clone, so only the new commits are downloaded
  git clone --reference "$HOME/paircars/P-AIRCARS-upstream" --dissociate \
    -b calculon-latest https://github.com/i4Ds/P-AIRCARS.git "$SRC"
  git -C "$SRC" remote add upstream https://github.com/devojyoti96/P-AIRCARS.git
  git -C "$SRC" remote set-url --push upstream DISABLED-do-not-push-to-upstream
else
  git -C "$SRC" fetch -q origin calculon-latest
  git -C "$SRC" checkout -q calculon-latest
  git -C "$SRC" merge -q --ff-only origin/calculon-latest
fi
git -C "$SRC" log -1 --format="P-AIRCARS %H %ad %s" --date=short
git -C "$SRC" tag -f "calculon-latest-$(date +%Y%m%d)" >/dev/null

# The documented environment (activate_conda.html), as for old and new.
if ! conda env list | grep -q "^$ENV "; then
  mamba create -y -n "$ENV" --override-channels -c conda-forge \
    python=3.10 gcc_linux-64=14 gxx_linux-64=14 gfortran_linux-64=14 cmake pkg-config pip
fi
conda activate "$ENV"
cd "$SRC"
pip install -e ".[dev]"

pip show paircars | grep -E "^(Version|Editable project location)"
cd /
python -c "import paircars, casatools, casatasks, casacore
import paircars.pipeline.master_flow, paircars.pipeline.do_imaging, paircars.utils.imaging
import paircars.utils.flagging, paircars.utils.ms_metadata
print('imports ok', paircars.__file__)"
command -v run-mwa-paircars init-paircars-setup
# a lock file of the environment, for provenance (one per install)
mkdir -p "$HOME/paircars/locks"
conda list --explicit --md5 > "$HOME/paircars/locks/$ENV-$(date +%Y%m%d).txt"
pip freeze --exclude-editable > "$HOME/paircars/locks/$ENV-$(date +%Y%m%d).pip.txt"
echo LATEST_INSTALL_OK
