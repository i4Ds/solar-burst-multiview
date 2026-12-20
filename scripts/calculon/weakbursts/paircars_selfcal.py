#!/usr/bin/env python3
"""Route C: P-AIRCARS intensity self-cal only (no polarisation self-cal).

The CLI run-mwa-selfcal always runs polarisation self-cal; main() has
do_polcal. Defaults otherwise as the CLI (int_solint 60 s, briggs 0,
amplitude-phase after phase-only). CPU_FRAC (env) is a fraction of the
whole node, as P-AIRCARS counts CPUs; routeC.sbatch sets it to the job's CPUs.

    python paircars_selfcal.py MS METAFITS WORKDIR CALDIR
"""

from __future__ import annotations

import os
import sys

from paircars.pipeline.do_selfcal import main

if __name__ == "__main__":
    ms, metafits, workdir, caldir = sys.argv[1:5]
    rc = main(ms, metafits, workdir, caldir, cal_applied=True, int_solint="60s",
               do_polcal=False, do_apcal=True, cpu_frac=float(os.environ.get("CPU_FRAC", "0.8")), mem_frac=0.6)
    print("SELFCAL_RESULT", rc, flush=True)
