#!/bin/bash
# Install the quiet-Sun controller on calculon from this repository checkout.
#   bash scripts/calculon/qs/install.sh            # copy code and configs
#   bash scripts/calculon/qs/install.sh --start    # and start the controller loop
#
# Layout on calculon (~/mwa/qs/bin is what every stage job runs):
#   ~/mwa/qs/bin/qs/                  this package
#   ~/mwa/qs/bin/solarburst/          src/solarburst
#   ~/mwa/qs/bin/*.py, *.sh           the reused scripts (burst_series.sh, make_cube.py, montage.py)
#   ~/mwa/qs/bin/configs/             configs/quiet, configs/qa
#   ~/mwa/qs/bin/COMMIT               git commit of the installed code (provenance)
#   ~/qs/                             status.md, status.json, controller.log, logs/
set -euo pipefail
HOST=${HOST:-calculon}
REPO=$(cd "$(dirname "$0")/../../.." && pwd)
STAGE=$(mktemp -d)
trap 'rm -rf "$STAGE"' EXIT
B=$STAGE/bin
mkdir -p "$B/configs" "$B/overnight"
cp -a "$REPO/scripts/calculon/qs" "$B/qs"
rm -rf "$B/qs/__pycache__" "$B/qs/columns/__pycache__"
cp -a "$REPO/src/solarburst" "$B/solarburst"
rm -rf "$B/solarburst/__pycache__"
for f in overnight/burst_series.sh overnight/paircars_submit.py overnight/make_cube.py overnight/montage.py \
         ../quiet_aia24.py ../quiet_paircars_aia.py ../quiet_ds_goes.py; do
  cp -p "$REPO/scripts/calculon/$f" "$B/"   # -p: unchanged files keep their time, rsync leaves them alone
done
cp -a "$REPO/configs/quiet" "$REPO/configs/qa" "$B/configs/"
# deep-dive jobs (scripts/calculon/deepdive) run from the same folder; --delete below would remove them otherwise
cp -p "$REPO"/scripts/calculon/deepdive/*.sbatch "$REPO"/scripts/calculon/deepdive/*.py "$B/" 2>/dev/null || true
git -C "$REPO" rev-parse --short HEAD > "$B/COMMIT"
git -C "$REPO" diff --quiet HEAD -- scripts/calculon src configs || echo "$(cat "$B/COMMIT")+dirty" > "$B/COMMIT"
chmod +x "$B"/*.sh "$B"/qs/*.sbatch
# burst_series.sh plots with $BIN/make_cube.py and $BIN/montage.py from ~/overnight/bin
ssh "$HOST" "mkdir -p ~/mwa/qs/bin ~/qs/logs"
# -c: compare content, so a running job never has an unchanged script replaced under it (F22)
rsync -a -c --delete "$B/" "$HOST:mwa/qs/bin/"
ssh "$HOST" 'mkdir -p ~/qs/logs ~/overnight/bin && cp ~/mwa/qs/bin/make_cube.py ~/mwa/qs/bin/montage.py ~/overnight/bin/ && cat ~/mwa/qs/bin/COMMIT'
if [[ ${1:-} == --start ]]; then
  ssh "$HOST" 'rm -f ~/qs/STOP; squeue -M calc-cpu -u $USER -h -n qs-controller | grep -q . && echo "controller already queued/running" || sbatch -M calc-cpu ~/mwa/qs/bin/qs/qs-controller.sbatch'
fi
