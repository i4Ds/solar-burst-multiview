"""Deep dive 26 March 2015, test: write cross-hand phase tables for one pair with a replaced phase.
usage: xp_tables.py <src caltables dir> <dst caltables dir> <variant: smooth|cena> <channels...>
smooth: the 3C444 phase fitted across all 24 channels by P-AIRCARS's own fitted_crossphase
        (what it does for calibrator data at 40 kHz), from ~/qs/1111376776_xphase_fit.tsv
cena:   the Cen A phase of 8 December 2015 for the same sub-channels, from ~/qs/1133581016_xphase.tsv
The bandpass tables are copied unchanged."""
import shutil, sys
from pathlib import Path
import numpy as np, pandas as pd
from casacore.tables import table
src, dst, var, chans = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], [int(c) for c in sys.argv[4:]]
dst.mkdir(parents=True, exist_ok=True)
H = Path.home() / "qs"
if var == "smooth":
    d = pd.read_csv(H / "1111376776_xphase_fit.tsv", sep="\t"); d["new"] = d["fit"].ffill()
else:
    d = pd.read_csv(H / "1133581016_xphase.tsv", sep="\t"); d["new"] = d["phase_deg"]
for ch in chans:
    for ext in ("bcal", "kcrosscal"):
        s = next(src.glob(f"calibrator_*_ch_{ch}.{ext}"))
        shutil.copytree(s, dst / s.name, dirs_exist_ok=True)
    kc = next(dst.glob(f"calibrator_*_ch_{ch}.kcrosscal"))
    with table(str(kc) + "/SPECTRAL_WINDOW", ack=False) as t:
        f = t.getcol("CHAN_FREQ")[0] / 1e6
    with table(str(kc), readonly=False, ack=False) as t:
        v = t.getcol("CPARAM")
        for k, fk in enumerate(f):
            j = int(np.argmin(np.abs(d.mhz.values - fk)))
            assert abs(d.mhz.values[j] - fk) < 0.01, (fk, d.mhz.values[j])
            v[:, k, 0] = np.exp(1j * np.radians(d["new"].values[j]))
        t.putcol("CPARAM", v)
        print(kc.name, [f"{x:.0f}" for x in np.angle(v[0, :, 0], deg=True)])
