#!/bin/bash
# Make figs/01_goes_dynspec for days that ran before the figure existed, and add it
# to their figs/index.json (after 00_). Other figures are not redone.
#   sbatch -M calc-cpu ~/mwa/qs/bin/qs/backfill_goes_dynspec.sbatch <obsid> [<obsid> ...]
#SBATCH --job-name=qs-goesds
#SBATCH --partition=cpu-daily
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --time=02:00:00
#SBATCH --output=/home2/%u/qs/logs/backfill-goesds-%j.out
set -uo pipefail
QS_BIN=${QS_BIN:-$HOME/mwa/qs/bin}
unset PAIRCARS_ENV; export PAIRCARS_VERSION=new
source "$HOME/paircars/env.sh" >/dev/null 2>&1
export PYTHONPATH=$QS_BIN MPLBACKEND=Agg
cd "$QS_BIN" || exit 1
python - "$@" <<'EOF'
import sys
from pathlib import Path
from qs import figs
from qs.common import load_catalogue, read_json, write_json, user
root = Path(f"/scratch/{user()}/qs")
for obsid in sys.argv[1:]:
    day = next(x for x in load_catalogue() if x.obsid == obsid)
    d = read_json(root / obsid / "derive.json")
    out = root / obsid / "figs" / "01_goes_dynspec.png"
    try:
        res = figs.fig_goes_dynspec(root, day, d, out)
    except Exception as e:  # noqa: BLE001
        print(f"FAIL {obsid}: {type(e).__name__}: {e}")
        continue
    if not res:
        print(f"SKIP {obsid}: no dynamic spectra")
        continue
    col, step, lede = res
    idx = read_json(root / obsid / "figs" / "index.json")
    figs_ = [e for e in idx.get("figures", []) if not e.get("file", "").startswith("01_goes")]
    entry = {"file": out.name, "column": col, "step": step, "lede": lede}
    pos = next((i + 1 for i, e in enumerate(figs_) if e.get("file", "").startswith("00_")), 0)
    figs_.insert(pos, entry)
    idx["figures"] = figs_
    write_json(root / obsid / "figs" / "index.json", idx)
    print(f"OK {obsid} {out}")
print("BACKFILL_DONE")
EOF
