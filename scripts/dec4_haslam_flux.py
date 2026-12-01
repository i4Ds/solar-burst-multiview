#!/usr/bin/env python3
"""4 December 2015: replace Oberoi 2017 Table 1 sky terms with Haslam 1982 at this pointing.

The 4 December CASA mean maps were scaled with the Table 1 T_Sky (a 2013
pointing, za 36°). The scan is near zenith (az 29.07°, za 5.15°), where
Haslam gives a sky 2–5× hotter. r_N is unchanged, so S_⊙ and the Mohan
F(ν) rise by the same factor and the mean T_B map scales linearly.

Same recipe as 8 December (1133581016). Idempotent: skips bands already
on Haslam. Originals are kept as *.table1.json / *.table1.npz.

    python scripts/dec4_haslam_flux.py
"""

from __future__ import annotations

import json
import shutil
import warnings
from pathlib import Path

import numpy as np

from solarburst import oberoi2017 as o

ROOT = Path(__file__).resolve().parents[1]
DEC4 = ROOT / "data" / "quiet2015" / "dec4"
BANDS = ("108", "162", "217", "240")
MID = "2015-12-04T03:52:27"
AZ, ZA = 29.07, 5.15


def main() -> None:
    warnings.filterwarnings("ignore")
    for lab in BANDS:
        jpath = DEC4 / f"{lab}MHz_flux.json"
        npath = DEC4 / f"{lab}MHz_tb.npz"
        rec = json.loads(jpath.read_text())
        if str(rec.get("t_sky_source", "")).startswith("haslam"):
            print(f"{lab} MHz already Haslam, skipped")
            continue
        jbak, nbak = jpath.with_suffix(".table1.json"), npath.with_suffix(".table1.npz")
        if not jbak.exists():
            shutil.copy2(jpath, jbak)
        if not nbak.exists():
            shutil.copy2(npath, nbak)

        sky = o.sky_terms_haslam(rec["freq_mhz"], time=MID, az_deg=AZ, za_deg=ZA)
        new = o.apply_sky_terms(rec, sky)
        ratio = new["s_odot_jy"] / rec["s_odot_jy"]
        new["haslam_rescale_from_table1"] = ratio
        o.write_json(new, jpath)

        z = dict(np.load(nbak))
        z["tb"] = z["tb"] * ratio
        z["f_nu_mean"] = z["f_nu_mean"] * ratio
        z["f_nu_std"] = z["f_nu_std"] * ratio
        z["s_odot_jy"] = np.float64(new["s_odot_jy"])
        np.savez_compressed(npath, **z)
        print(
            f"{lab} MHz  T_Sky {rec['t_sky_K']:.0f} → {new['t_sky_K']:.0f} K  "
            f"S {rec['s_odot_sfu']:.2f} → {new['s_odot_sfu']:.2f} SFU  ×{ratio:.2f}  "
            f"peak {np.nanmax(z['tb']) / 1e6:.2f} MK  F(ν) {z['f_nu_mean']:.1f}"
        )


if __name__ == "__main__":
    main()
