"""Run one stage command and turn its exit code into a state marker.

    python -m qs.run <root> <obsid> <state-key> -- <command...>

exit 0 -> ok, 3 -> poor, 4 -> fail ("mismatch": data do not match the recipe),
anything else -> fail. The marker text holds the Slurm job id and log path.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qs.common import State  # noqa: E402


def main() -> int:
    a = sys.argv[1:]
    root, obsid, key = a[0], a[1], a[2]
    cmd = a[a.index("--") + 1:]
    st = State(Path(root), obsid)
    job = os.environ.get("SLURM_JOB_ID", "local")
    log = os.environ.get("QS_LOG", "")
    t0 = time.time()
    print(f"QS_RUN {obsid} {key} job {job}: {' '.join(cmd)}", flush=True)
    try:
        rc = subprocess.run(cmd).returncode
    except Exception as e:  # noqa: BLE001
        print(f"QS_RUN exception {e}", flush=True)
        rc = 1
    mins = (time.time() - t0) / 60
    info = f"job {job} rc {rc} {mins:.1f} min log {log}"
    if rc == 0:
        st.set(key, "ok", info)
    elif rc == 3:
        st.set(key, "poor", info)
    elif rc == 4:
        st.set(key, "fail", "mismatch " + info)
    else:
        st.set(key, "fail", info)
    (st.dir / f"{key}.jobid").unlink(missing_ok=True)
    print(f"QS_RUN_END {obsid} {key} rc={rc}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
