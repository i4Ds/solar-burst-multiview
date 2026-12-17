#!/bin/bash
# Mac: start the Jupyter server for the walkthrough notebook inside the Colima container `paircars`
# and make it reachable at http://127.0.0.1:8890 on the Mac (docs/paircars-walkthrough-dec4.md).
# Run walkthrough/mac/setup_nb.sh once before. Stop with: walkthrough/mac/jupyter.sh stop
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
DATA="${PAIRCARS_DATA:-$REPO/../P-AIRCARS-data}"
PORT=8890
CTX=(docker --context colima-paircars)
SSHCFG="$HOME/.colima/_lima/colima-paircars/ssh.config"
TOKFILE="$DATA/walkthrough/.jupyter_token"     # kept outside the repo; stays the same between starts

stop() {
  "${CTX[@]}" exec paircars pkill -u paircars -f "jupyter-lab.*$PORT" 2>/dev/null || true
  "${CTX[@]}" exec paircars pkill -u paircars -f rosetta_nudge.sh 2>/dev/null || true
  pkill -f "ssh .*-L 127.0.0.1:$PORT:" 2>/dev/null || true
}
if [[ "${1:-}" == stop ]]; then stop; echo "stopped"; exit 0; fi

colima status paircars >/dev/null 2>&1 || colima start paircars
"${CTX[@]}" start paircars >/dev/null
mkdir -p "$DATA/walkthrough/nb"
# the kernel imports wt.py and wt_figs.py from here, so keep them in step with the repo
rsync -a "$HERE/../wt.py" "$HERE/../wt_figs.py" "$HERE/rosetta_nudge.sh" "$DATA/walkthrough/nb/"
[[ -s "$TOKFILE" ]] || { openssl rand -hex 24 > "$TOKFILE"; chmod 600 "$TOKFILE"; }
TOKEN="$(cat "$TOKFILE")"
stop
"${CTX[@]}" exec -d -u paircars \
  -e HOME=/home/paircars -e PYTHONNOUSERSITE=1 -e PAIRCARS_P=/data/walkthrough/paircars -e WALKTHROUGH_DIR=/data/walkthrough/nb \
  paircars bash -lc "source /opt/miniforge3/etc/profile.d/conda.sh && conda activate paircars_nb && \
    cd /data/walkthrough/nb && exec jupyter-lab --no-browser --ip=0.0.0.0 --port=$PORT \
    --IdentityProvider.token=$TOKEN --ServerApp.root_dir=/data/walkthrough/nb > /data/walkthrough/nb/jupyter.log 2>&1"
# Rosetta sometimes deadlocks the kernel; this wakes idle Python processes (see rosetta_nudge.sh)
"${CTX[@]}" exec -d -u paircars paircars bash /data/walkthrough/nb/rosetta_nudge.sh
IP="$("${CTX[@]}" inspect paircars --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}')"
# the container has no published ports: tunnel through the Colima VM to the container's address
ssh -F "$SSHCFG" -f -N -o ExitOnForwardFailure=yes -L "127.0.0.1:$PORT:$IP:$PORT" lima-colima-paircars
for _ in $(seq 30); do curl -s -o /dev/null "http://127.0.0.1:$PORT/api?token=$TOKEN" && break; sleep 1; done
curl -sf -o /dev/null "http://127.0.0.1:$PORT/api?token=$TOKEN" || { echo "server did not start, see $DATA/walkthrough/nb/jupyter.log"; exit 1; }
echo
echo "Jupyter server URL (VS Code: Select Kernel > Existing Jupyter Server, paste this):"
echo "  http://127.0.0.1:$PORT/?token=$TOKEN"
echo "Then pick the kernel 'P-AIRCARS walkthrough (paircars_nb)'."
