"""Sun total flux in each test image against the calibration-free Oberoi et al. (2017) flux.

Oberoi, Sharma & Rogers 2017 (Solar Phys 292:75) get the Sun's flux density from the normalised
cross-correlation of a short baseline, a sky model (Haslam 408 MHz) and the known MWA tile beam,
receiver and ground temperatures. It needs no calibrator and does not depend on the antenna gains.
P-AIRCARS computes it as its "dynamic spectrum" (paircars.utils.ds_utils), but on 1 Dec 2015 with
three 55-71 m baselines (Tile011-012/013/014), where the Sun is partly resolved, and without the
correction for that (paper section 3.6). Here every estimate is divided by the fraction of the
Sun's flux its baselines see, computed from the standard run's image (radial |FFT| at the baseline
length, clean-beam taper divided out).

Inputs (data/quiet2013/fulltest, copied from calculon):
  ds_paircars/  P-AIRCARS's own dynamic spectra of qs2_1132976944_ch<pair> (+ baselines.json)
  ds_8m/ch<N>/  scripts/calculon/qs2013/oberoi_short.py, 6 shortest baselines (8 m)
  ds_10wl/ch<N>/ same, 6 baselines closest to 10 wavelengths (the paper's choice)
  fits/reference_<pair>.fits  standard-run image at 03:51:14 UT (only its shape is used)
and configs/quiet/calibrators_2013_fulltest_images.csv (image metrics, full_metrics.py).

    python scripts/qs2013/oberoi_compare.py [--svg figures/quiet2013/flux_spectrum_oberoi.svg]
Writes configs/quiet/calibrators_2013_oberoi_flux.csv.
"""
import argparse
import glob
import json

import matplotlib
import numpy as np
import pandas as pd
from astropy.io import fits
from astropy.time import Time

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

C = 299792458.0
D = "data/quiet2013/fulltest"
PAIRS = {84: "84-85", 85: "84-85", 125: "125-126", 126: "125-126", 169: "169-170", 170: "169-170"}


def seen_fraction(fn, fmhz, lengths_m):
    """Fraction of the Sun's flux a baseline of each length sees, from the image's shape."""
    h = fits.getheader(fn)
    d = fits.getdata(fn)[0, 0].astype(float)
    n = d.shape[0]
    dx = np.radians(abs(h["CDELT1"]) / 3600)          # CDELT in arcsec
    rs = h["RSUN_OBS"] / abs(h["CDELT1"])
    y, x = np.mgrid[:n, :n]
    r = np.hypot(x - h["CRPIX1"] + 1, y - h["CRPIX2"] + 1) / rs
    d = np.where(r <= 2, np.nan_to_num(d), 0.0)
    F = np.abs(np.fft.fftshift(np.fft.fft2(d)))
    uax = np.fft.fftshift(np.fft.fftfreq(n, d=dx))
    U, V = np.meshgrid(uax, uax)
    R = np.hypot(U, V)
    du = uax[1] - uax[0]
    rb = np.arange(0, 80, du)
    prof = np.array([F[np.abs(R - q) < du / 2].mean() for q in rb]) / F[n // 2, n // 2]
    bm = np.radians(h["BMAJ"]) * np.radians(h["BMIN"])
    out = []
    for L in lengths_m:
        u = L / (C / fmhz / 1e6)
        out.append(np.interp(u, rb, prof) / np.exp(-(np.pi * u) ** 2 * bm / (4 * np.log(2))))
    return float(np.mean(out))


def image_times(m):
    s = m.image.str.split("_").str[1]
    return Time([f"{a[0:4]}-{a[4:6]}-{a[6:8]}T{a[8:10]}:{a[10:12]}:{a[12:]}" for a in s]).unix


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--svg", default="figures/quiet2013/flux_spectrum_oberoi.svg")
    ap.add_argument("--csv", default="configs/quiet/calibrators_2013_oberoi_flux.csv")
    a = ap.parse_args()
    m = pd.read_csv("configs/quiet/calibrators_2013_fulltest_images.csv")
    m["t"] = image_times(m)
    rows = []
    for est in ["ds_paircars", "ds_8m", "ds_10wl"]:
        for ch, pair in PAIRS.items():
            if est == "ds_paircars":
                fs = [f for f in glob.glob(f"{D}/{est}/*_ds.npy")
                      if abs(float(f.split("freq_")[1].split("MHz")[0]) - (ch * 1.28)) < 1]
                bl = json.load(open(f"{D}/{est}/baselines.json"))
            else:
                fs = glob.glob(f"{D}/{est}/ch{ch}/*_ds.npy")
                bl = json.load(open(f"{D}/{est}/ch{ch}/baselines.json"))
            fr, _, times, _, sfu, _ = np.load(fs[0], allow_pickle=True)
            fq = float(np.mean(fr))
            frac = seen_fraction(f"{D}/fits/reference_{pair}.fits", fq, [b["length_m"] for b in bl])
            tt = Time(list(times)).unix
            ds = np.nanmean(sfu, axis=0) * 1e4                 # Jy, mean over the 6 fine channels
            for v, g in m[(m.pair == pair) & (np.abs(m.freq_mhz - fq) < 1)].groupby("variant"):
                pairs_ = [(r.flux_2rsun_jy, np.nanmean(ds[np.abs(tt - r.t) <= 5])) for r in g.itertuples()]
                img, raw = np.median([p[0] for p in pairs_]), np.nanmedian([p[1] for p in pairs_])
                rows.append(dict(estimate=est, freq_mhz=round(fq, 2), variant=v,
                                 baselines_m="/".join(f"{b['length_m']:.0f}" for b in bl),
                                 image_flux_jy=img, oberoi_raw_jy=raw, seen_fraction=round(frac, 3),
                                 oberoi_jy=raw / frac, image_over_oberoi=img / (raw / frac)))
    r = pd.DataFrame(rows)
    r.to_csv(a.csv, index=False, float_format="%.4g")
    print(r[r.variant.isin(["reference", "none"])].pivot_table(
        index=["freq_mhz"], columns=["estimate", "variant"], values="image_over_oberoi").round(2).to_string())

    # figure: flux spectrum
    fig, ax = plt.subplots(figsize=(10, 6), constrained_layout=True)
    fq = np.linspace(100, 225, 200)
    p = np.poly1d([-1.93715165e-06, 7.84627718e-04, -3.15744433e-02, 2.32834400e-01])  # selfcal_utils.get_quiet_sun_flux
    ax.plot(fq, p(fq), color="#B3B3B3", lw=6, alpha=.6, label="quiet-Sun model curve that P-AIRCARS uses without a calibrator")
    sty = {"ds_10wl": ("-s", 2.5, 8, 1, "Oberoi et al. 2017 from the raw data, baselines ≈10 λ (28 / 19 / 14 m), as in the paper"),
           "ds_8m": ("--^", 1.2, 6, .7, "same, shortest baselines (8 m)"),
           "ds_paircars": (":v", 1.2, 6, .7, "same baselines as P-AIRCARS (55-71 m), corrected for resolving the Sun")}
    for est, (ls, lw, ms, al, lab) in sty.items():
        g = r[(r.estimate == est) & (r.variant == "reference")].sort_values("freq_mhz")
        ax.plot(g.freq_mhz, g.oberoi_jy / 1e4, ls, color="#185FA5", lw=lw, ms=ms, alpha=al, label=lab)
    g = r[(r.estimate == "ds_paircars") & (r.variant == "reference")].sort_values("freq_mhz")
    ax.plot(g.freq_mhz, g.oberoi_raw_jy / 1e4, ":", color="#85B7EB", lw=1.2,
            label="P-AIRCARS's own value (55-71 m, no such correction)")
    col = {"reference": "#2C2C2C", "near": "#534AB7", "d7": "#1D9E75", "d440": "#D85A30", "none": "#BA7517"}
    mk = {"reference": "o", "near": "D", "d7": "P", "d440": "X", "none": "*"}
    lab = {"reference": "image: standard run (same-day Cen A, P-AIRCARS's calibrator step)",
           "near": "image: same-day Cen A, bandpass outside P-AIRCARS",
           "d7": "image: Cen A +7 days, outside", "d440": "image: Hyd A −440 days, outside",
           "none": "image: no calibrator (Sun only)"}
    dx = {"reference": 0, "near": -1.6, "d7": -0.8, "d440": 0.8, "none": 1.6}
    gi = r[r.estimate == "ds_10wl"]
    for v in ["reference", "near", "d7", "d440", "none"]:
        g = gi[gi.variant == v].sort_values("freq_mhz")
        x, y = g.freq_mhz.values + dx[v], g.image_flux_jy.values / 1e4
        ax.plot(x, np.clip(y, 0.4, None), mk[v], color=col[v], ms=11 if v == "reference" else 9,
                mec="white", mew=.8, ls="none", label=lab[v])
        low = [(xi, yi) for xi, yi in zip(x, y) if yi < 0.4]
        if low:
            ax.annotate("Hyd A −440 d at 160 MHz: " + " and ".join(f"{yi:.2f}" for _, yi in low) + " SFU (run failed)",
                        (low[0][0], 0.4), xytext=(low[0][0] + 4, 1.2), fontsize=9, color=col[v],
                        arrowprops=dict(arrowstyle="->", color=col[v]))
    ax.set_xlabel("frequency (MHz)")
    ax.set_ylabel("Sun total flux (SFU = 10$^4$ Jy), median of 28 images over 4.6 min")
    ax.set_ylim(0, 14)
    ax.set_xlim(100, 225)
    ax.grid(alpha=.3)
    ax.legend(fontsize=8.5, loc="upper left", frameon=False)
    ax.set_title("1 Dec 2015 Sun: total flux from each calibration choice against the calibration-free "
                 "Oberoi et al. 2017 value", fontsize=11)
    fig.savefig(a.svg)
    fig.savefig(a.svg.replace(".svg", ".png"), dpi=85)


if __name__ == "__main__":
    main()
