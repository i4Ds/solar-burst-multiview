#!/bin/bash
# Mac: install the walkthrough notebook into the Colima P-AIRCARS container (docs/paircars-mac.md).
# Needs the data copied to ../P-AIRCARS-data/walkthrough/paircars and the calculon P-AIRCARS clone in
# ../P-AIRCARS-data/walkthrough/P-AIRCARS-fd52 (see walkthrough/README.md).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
DATA="${PAIRCARS_DATA:-$REPO/../P-AIRCARS-data}"
CTX=(docker --context colima-paircars)
colima status paircars >/dev/null 2>&1 || colima start paircars
"${CTX[@]}" start paircars >/dev/null
mkdir -p "$DATA/walkthrough/nb"
rsync -a "$HERE/../wt.py" "$HERE/../wt_figs.py" "$HERE/../paircars_walkthrough.py" "$HERE/../paircars_walkthrough.ipynb" \
  "$HERE/../build_ipynb.py" "$HERE/../run_cells.py" "$DATA/walkthrough/nb/"
"${CTX[@]}" cp "$REPO/scripts/paircars-mac/macos_fixes.py" paircars:/tmp/macos_fixes.py
"${CTX[@]}" cp "$REPO/scripts/paircars-mac/mac_resources.py" paircars:/tmp/mac_resources.py
"${CTX[@]}" cp "$HERE/install_nb_env.sh" paircars:/tmp/install_nb_env.sh
"${CTX[@]}" exec paircars bash /tmp/install_nb_env.sh
