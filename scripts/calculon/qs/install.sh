#!/bin/bash
# Install the quiet-Sun controller on calculon from this repository checkout.
#   bash scripts/calculon/qs/install.sh            # copy code and configs
#   bash scripts/calculon/qs/install.sh --start    # and start the controller loop
#
# Layout on calculon (~/mwa/qs/bin is what every stage job runs):
#   ~/mwa/qs/bin/qs/                  this package
#   ~/mwa/qs/bin/solarburst/          src/solarburst
#   ~/mwa/qs/bin/*.py, *.sh, *.sbatch the reused scripts (CASA frames, flux, mean,
#                                     burst_series.sh, make_cube.py, rapthor-quiet.sbatch, ...)
#   ~/mwa/qs/bin/configs/             configs/quiet, configs/rapthor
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
for f in quiet_noon_casa_snap.py quiet_noon_mean_tb.py sharma2020_oberoi_flux.py rapthor-quiet.sbatch \
         rapthor_filter_skymodel.py overnight/burst_series.sh overnight/make_cube.py overnight/montage.py; do
  cp "$REPO/scripts/calculon/$f" "$B/"
done
cp -a "$REPO/configs/quiet" "$REPO/configs/rapthor" "$B/configs/"
git -C "$REPO" rev-parse --short HEAD > "$B/COMMIT"
git -C "$REPO" diff --quiet HEAD -- scripts/calculon src configs || echo "$(cat "$B/COMMIT")+dirty" > "$B/COMMIT"
chmod +x "$B"/*.sh "$B"/*.sbatch "$B"/qs/*.sbatch
# burst_series.sh plots with $BIN/make_cube.py and $BIN/montage.py from ~/overnight/bin
ssh "$HOST" "mkdir -p ~/mwa/qs/bin ~/qs/logs"
rsync -a --delete "$B/" "$HOST:mwa/qs/bin/"
ssh "$HOST" 'mkdir -p ~/qs/logs ~/overnight/bin && cp ~/mwa/qs/bin/make_cube.py ~/mwa/qs/bin/montage.py ~/overnight/bin/ && cat ~/mwa/qs/bin/COMMIT'
if [[ ${1:-} == --start ]]; then
  ssh "$HOST" 'rm -f ~/qs/STOP; squeue -M calc-cpu -u $USER -h -n qs-controller | grep -q . && echo "controller already queued/running" || sbatch -M calc-cpu ~/mwa/qs/bin/qs/qs-controller.sbatch'
fi
