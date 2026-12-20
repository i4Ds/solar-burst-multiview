"""Submit a P-AIRCARS run from inside a Slurm job (the quiet-Sun controller).

Same arguments as run-mwa-paircars. Why this exists (19 Dec 2026): the Prefect
server and its PostgreSQL run on the login node (docs/calculon-paircars.md).
run-mwa-paircars checks for the server at 0.0.0.0:4260, which on a compute
node means the compute node itself. Finding nothing there, it started a second
server and database on calc-c-001 and rewrote the shared settings file. That
server died with the job, and from then on every run got "500 Internal Server
Error". This wrapper checks the login-node server instead and never starts one;
when it is not usable it exits with QS_PREFECT_DOWN (fix library F4).

P-AIRCARS itself is not changed: only its server check is replaced, in this
process.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.parse
import urllib.request

URL = os.environ.get("QS_PREFECT_URL", "http://calc-m-001:4260/api")


def _get(path: str, body: dict | None = None) -> tuple[int, str]:
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(URL + path, data=data, headers={"Content-Type": "application/json"},
                                 method="GET" if body is None else "POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.read(200).decode(errors="replace")
    except Exception as e:      # HTTP 500, refused, timeout
        return getattr(e, "code", 0), str(e)[:200]


def server_problem() -> str | None:
    code, txt = _get("/health")
    if code != 200 or "true" not in txt:
        return f"health {code} {txt}"
    # /health does not touch the database; a query does (Postgres down: 500)
    code, txt = _get("/flows/filter", {"limit": 1})
    if code != 200:
        return f"database query {code} {txt}"
    from paircars.utils import prefect_setup_utils as pu
    import numpy as np
    cfg_file = f"{pu.get_datadir()}/{pu.username}/prefect_slurm/prefect.config.npy"
    cfg = np.load(cfg_file, allow_pickle=True).all()
    want = urllib.parse.urlparse(URL).hostname
    got = urllib.parse.urlparse(cfg.get("NODE_URL", "")).hostname
    if got != want:
        return f"settings file {cfg_file} sends workers to {got}, not {want}"
    return None


def main() -> int:
    bad = server_problem()
    if bad:
        print(f"QS_PREFECT_DOWN {URL}: {bad}", flush=True)
        return 3
    import paircars.pipeline.run_paircars as rp
    rp.prefect_server_status = lambda scheduler_name="local": True
    sys.argv[0] = "run-mwa-paircars"
    return rp.cli()


if __name__ == "__main__":
    sys.exit(main())
