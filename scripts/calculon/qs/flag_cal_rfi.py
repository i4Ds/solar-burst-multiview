"""Fix F11 by hand: flag narrow-band interference in a calibrator copy.

Finds the fine channels that test C03 calls interference (median Stokes I
amplitude more than calibrator.interference_sigma.warn robust sigma above its
neighbours, configs/qa/limits.yaml) and sets FLAG on them for all rows. It
repeats until no unflagged channel is an outlier (at most --rounds times).

Only the per-pair calibrator copy under the P-AIRCARS data folder
(<base>/data/qs_<cal>_ch<pair>/) is changed, never the extracted raw MS. The
flags before the change are saved next to it as FLAG_before_F11.npy, and the
channels flagged are written to F11_flagged.json.

    python flag_cal_rfi.py <calibrator.ms> [--dry-run] [--rounds 4]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import yaml

from solarburst.qa.measure import local_outliers, ms_amplitude_spectrum
from solarburst.qa.run import _configs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("ms", type=Path)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--rounds", type=int, default=4)
    ap.add_argument("--max-channels", type=int, default=6,
                    help="stop if more than this many channels would be flagged (not narrow-band)")
    a = ap.parse_args()
    if "/raw/" in str(a.ms.resolve()):
        sys.exit("refusing to change an extracted raw MS; give the per-pair copy under paircars/data")
    c = yaml.safe_load((_configs() / "limits.yaml").read_text())["calibrator"]
    warn = c["interference_sigma"]["warn"]
    from casacore.tables import table
    flagged: list[dict] = []
    backup = a.ms.parent / "FLAG_before_F11.npy"
    for rnd in range(a.rounds):
        amp, freq = ms_amplitude_spectrum(a.ms, tuple(c["baseline_m"]))
        z = local_outliers(amp, c["interference_window_channels"])
        z[~np.isfinite(amp)] = 0.0
        bad = [int(i) for i in np.where(z > warn)[0]]
        print(f"round {rnd}: worst {np.nanmax(z):.2f} sigma; outliers "
              + (", ".join(f"ch {i} {freq[i] / 1e6:.3f} MHz {z[i]:.1f} sigma" for i in bad) or "none"))
        if not bad:
            break
        if len(flagged) + len(bad) > a.max_channels:
            sys.exit(f"more than {a.max_channels} channels: not narrow-band interference, nothing more flagged")
        flagged += [{"channel": i, "mhz": round(freq[i] / 1e6, 4), "sigma": round(float(z[i]), 2), "round": rnd}
                    for i in bad]
        if a.dry_run:
            break
        with table(str(a.ms), readonly=False, ack=False) as t:
            fl = t.getcol("FLAG")
            if not backup.exists():
                np.save(backup, fl)
            fl[:, bad, :] = True
            t.putcol("FLAG", fl)
    if not a.dry_run and flagged:
        rec = a.ms.parent / "F11_flagged.json"
        old = json.loads(rec.read_text()) if rec.exists() else []
        rec.write_text(json.dumps(old + [{"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "ms": a.ms.name,
                                          "warn_sigma": warn, "flagged": flagged}], indent=1))
    print(f"F11 {'would flag' if a.dry_run else 'flagged'} {len(flagged)} channel(s) in {a.ms}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
