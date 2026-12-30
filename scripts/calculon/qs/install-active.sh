#!/bin/bash
# Install the bursts pipeline on calculon (30 Dec 2026): the quiet-Sun controller code into
# its own folder, ~/mwa/active/bin, so an install never replaces a file a quiet-Sun job reads.
#   bash scripts/calculon/qs/install-active.sh            # copy code and configs
#   bash scripts/calculon/qs/install-active.sh --start    # and start as-controller
set -euo pipefail
HOST=${HOST:-calculon}
REPO=$(cd "$(dirname "$0")/../../.." && pwd)
STAGE=$(mktemp -d)
trap 'rm -rf "$STAGE"' EXIT
B=$STAGE/bin
mkdir -p "$B/configs"
cp -a "$REPO/scripts/calculon/qs" "$B/qs"
rm -rf "$B/qs/__pycache__" "$B/qs/columns/__pycache__"
cp -a "$REPO/src/solarburst" "$B/solarburst"
rm -rf "$B/solarburst/__pycache__"
for f in overnight/burst_series.sh overnight/paircars_submit.py overnight/make_cube.py overnight/montage.py \
         ../quiet_aia24.py ../quiet_paircars_aia.py ../quiet_ds_goes.py; do
  cp -p "$REPO/scripts/calculon/$f" "$B/"
done
cp -a "$REPO/configs/quiet" "$REPO/configs/active" "$REPO/configs/qa" "$B/configs/"
git -C "$REPO" rev-parse --short HEAD > "$B/COMMIT"
git -C "$REPO" diff --quiet HEAD -- scripts/calculon src configs || echo "$(cat "$B/COMMIT")+dirty" > "$B/COMMIT"
chmod +x "$B"/*.sh "$B"/qs/*.sbatch
ssh "$HOST" "mkdir -p ~/mwa/active/bin ~/active/logs ~/active/locks"
rsync -a -c --delete "$B/" "$HOST:mwa/active/bin/"
ssh "$HOST" 'cat ~/mwa/active/bin/COMMIT'
if [[ ${1:-} == --start ]]; then
  ssh "$HOST" 'rm -f ~/active/STOP; squeue -M calc-cpu -u $USER -h -n as-controller | grep -q . && echo "as-controller already queued/running" || sbatch -M calc-cpu ~/mwa/active/bin/qs/as-controller.sbatch'
fi
