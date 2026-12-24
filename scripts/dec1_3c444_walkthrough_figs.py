"""Figures for the 1 Dec 2015 3C444 walkthrough (docs/dec1-3c444-walkthrough.md).

The numbers below were measured on calculon with scripts/calculon/dec1_3c444/
cmp_bcal.py (bandpass amplitudes), raw_levels.py (raw visibilities) and read from
the half-sky dirty images (allsky.sbatch). Beam maps are the rough tile model of
tile_beam.py (4x4 array factor x ground plane x short dipole), not the FEE model.

Output: figures/quiet2015/dec1_3c444/walkthrough/W*.{svg,png}
"""
from pathlib import Path

import astropy.units as u
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from astropy.coordinates import AltAz, EarthLocation, SkyCoord, get_sun
from astropy.time import Time

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "figures/quiet2015/dec1_3c444/walkthrough"
OUT.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"svg.fonttype": "none", "font.size": 11})
C3, CA, SUN, BAD = "#0b4f8a", "#7a7a7a", "#e08a00", "#f6d5d5"

MHZ = np.array([79.36, 80.64, 88.32, 89.60, 97.28, 98.56, 107.52, 108.80, 119.04, 120.32, 131.84,
                133.12, 144.64, 145.92, 160.00, 161.28, 177.92, 179.20, 195.84, 197.12, 216.32,
                217.60, 239.36, 240.64])
# cmp_bcal.py: median |gain| over antennas and fine channels, with 10th/90th percentile
G3 = np.array([0.4948, 0.5081, 0.6691, 0.6763, 0.7434, 0.7625, 0.8123, 0.8349, 0.9278, 0.9539, 0.9649,
               0.9701, 1.0249, 1.0501, 1.3395, 1.3378, 6.4134, 6.9344, 13.3801, 13.5837, 17.6943,
               17.8463, 14.7339, 14.7427])
G3_10 = np.array([.402, .420, .563, .546, .639, .660, .716, .744, .816, .842, .566, .542, .316, .321,
                  1.101, 1.090, 2.033, 2.313, 3.833, 3.954, 6.326, 6.463, 4.124, 3.830])
G3_90 = np.array([.893, .934, .972, 1.0, .959, .994, .972, 1.0, 1.073, 1.105, 4.398, 4.434, 4.617, 4.361,
                  1.534, 1.541, 13.266, 14.273, 27.536, 28.276, 38.744, 39.752, 55.603, 56.520])
GA = np.array([0.4866, 0.5027, 0.6566, 0.6702, 0.7275, 0.7496, 0.8101, 0.8372, 0.9446, 0.9722, 1.1320,
               1.1696, 1.3228, 1.3512, 1.4382, 1.4398, 1.2834, 1.2700, 1.1122, 1.1014, 0.8671, 0.8538,
               0.4612, 0.4365])
GA_10 = np.array([.405, .421, .553, .570, .632, .645, .723, .756, .868, .895, 1.049, 1.085, 1.186, 1.209,
                  1.211, 1.203, 1.0, .980, .810, .803, .610, .599, .304, .283])
GA_90 = np.array([.896, .887, .949, .942, .925, .934, .955, .984, 1.045, 1.070, 1.212, 1.258, 1.450, 1.478,
                  1.605, 1.617, 1.476, 1.460, 1.304, 1.296, 1.030, 1.016, .576, .552])
# raw_levels.py: median raw autocorrelation and |cross-correlation|, 3C444 scan / Cen A scan
AUTO = np.array([.52, .52, .52, .53, .54, .54, .54, .54, .54, .53, .51, .50, .48, .48, .56, .57, .71, .72,
                 .81, .82, 1.03, 1.05, 1.11, 1.10])
CROSS = np.array([.30, .29, .28, .27, .25, .24, .20, .20, .19, .19, .19, .18, .17, .17, .16, .16, .19, .20,
                  .25, .26, .38, .39, .44, .44])
# half-sky dirty images: brightest pixel within 1.5 deg of the Sun and of 3C444
IMG_F = np.array([108.2, 132.5, 145.3, 160.6, 178.6, 217.0, 240.0])
IMG_SUN = np.array([8, 196, 156, 9, 532, 2887, 2082])
IMG_3C = np.array([45, 37, 32, 29, 25, 96, 100])
FAIL = [(126, 150), (170, 245)]   # bands where the 3C444 calibration failed

MWA = EarthLocation(lat=-26.703319 * u.deg, lon=116.67081 * u.deg, height=377 * u.m)
T3 = Time("2015-12-01T07:04:47", scale="utc")
TA = Time("2015-12-01T01:04:00", scale="utc")
TS = Time("2015-12-01T03:51:00", scale="utc")
D3 = np.array([3, 8, 13, 18, 2, 7, 12, 17, 1, 6, 11, 16, 0, 5, 10, 15])
DA = np.array([0, 0, 0, 0, 2, 2, 2, 2, 4, 4, 4, 4, 6, 6, 6, 6])


def save(fig, name):
    for ext in ("svg", "png"):
        fig.savefig(OUT / f"dec1_3c444_{name}.{ext}", dpi=130, bbox_inches="tight")
    plt.close(fig)


def shade(ax):
    for a, b in FAIL:
        ax.axvspan(a, b, color=BAD, zorder=0, lw=0)


def tile_power(alt, az, f, delays):
    za = np.radians(90 - alt); a = np.radians(az)
    e, n, up = np.sin(za) * np.sin(a), np.sin(za) * np.cos(a), np.cos(za)
    i = np.arange(16); x = (i % 4 - 1.5) * 1.1; y = (1.5 - i // 4) * 1.1
    ph = 2 * np.pi * f * (delays[:, None] * 435e-12 - (x[:, None] * e.ravel() + y[:, None] * n.ravel()) / 299792458.0)
    af = (np.abs(np.exp(1j * ph).sum(0)) ** 2).reshape(np.shape(alt))
    gp = (2 * np.sin(2 * np.pi * 0.3 * up * f / 299792458.0)) ** 2
    return af * gp * 0.5 * ((1 - e ** 2) + (1 - n ** 2))


def altaz(c, t):
    a = c.transform_to(AltAz(obstime=t, location=MWA))
    return a.alt.deg, a.az.deg


def sun_at(t):
    s = get_sun(t)   # geocentric; .icrs would be seen from the barycentre
    return SkyCoord(s.ra, s.dec, frame="icrs")


def w1_gains():
    fig, ax = plt.subplots(figsize=(9, 4.6))
    shade(ax)
    ax.fill_between(MHZ, GA_10, GA_90, color=CA, alpha=.25, lw=0)
    ax.fill_between(MHZ, G3_10, G3_90, color=C3, alpha=.18, lw=0)
    ax.plot(MHZ, GA, "o-", color=CA, label="Cen A scan, 01:02 UT (works)")
    ax.plot(MHZ, G3, "o-", color=C3, label="3C444 scan, 07:04 UT")
    ax.set_yscale("log"); ax.set_xlabel("frequency (MHz)"); ax.set_ylabel("bandpass gain amplitude")
    ax.set_title("Bandpass gain from each calibrator (median over tiles; band: 10-90 % of tiles)")
    ax.text(138, .24, "3C444 fails", ha="center", color="#a33"); ax.text(207, .24, "3C444 fails", ha="center", color="#a33")
    ax.legend(loc="upper left", frameon=False); ax.set_ylim(.2, 100)
    save(fig, "W1_gains")


def w2_raw():
    fig, ax = plt.subplots(figsize=(9, 4.2))
    shade(ax)
    ax.plot(MHZ, G3 / GA, "o-", color=C3, label="bandpass gain, 3C444 / Cen A")
    ax.plot(MHZ, AUTO, "s-", color="#2a9d55", label="raw autocorrelation, 3C444 scan / Cen A scan")
    ax.plot(MHZ, CROSS, "^-", color=CA, label="raw cross-correlation, 3C444 scan / Cen A scan")
    ax.axhline(1, color="k", lw=.6)
    ax.set_yscale("log"); ax.set_xlabel("frequency (MHz)"); ax.set_ylabel("ratio")
    ax.set_title("The solved gain jumps 30x; the raw signal level does not")
    ax.legend(loc="upper left", frameon=False); ax.set_ylim(.1, 60)
    save(fig, "W2_raw_vs_gain")


def w3_sky():
    c3 = SkyCoord("22h14m25.54s", "-17d01m40.3s"); ca = SkyCoord("13h25m27.6s", "-43d01m09s")
    fig, axs = plt.subplots(1, 2, figsize=(11, 5.6), subplot_kw={"projection": "polar"})
    for ax, t, cal, name, tt in [(axs[0], TA, ca, "Cen A", "Cen A scan, 01:02 UT"),
                                 (axs[1], T3, c3, "3C444", "3C444 scan, 07:04 UT")]:
        ax.set_theta_zero_location("N"); ax.set_theta_direction(-1); ax.set_rlim(0, 90)
        ax.set_rticks([30, 60, 90]); ax.set_yticklabels(["60°", "30°", "horizon"], color="#777", fontsize=9)
        ax.set_xticks(np.radians([0, 90, 180, 270])); ax.set_xticklabels(["N", "E", "S", "W"])
        for c, lab, col, mk in [(cal, name, C3, "o"), (sun_at(t), "Sun", SUN, "*")]:
            al, az = altaz(c, t)
            ax.plot(np.radians(az), 90 - al, mk, ms=16 if mk == "*" else 11, color=col)
            ax.annotate(f"{lab}\nelev. {al:.0f}°", (np.radians(az), 90 - al), xytext=(10, -22),
                        textcoords="offset points", color=col, fontsize=10)
        sep = cal.separation(sun_at(t)).deg
        ax.set_title(f"{tt}\nSun {sep:.0f}° from the calibrator", pad=14)
    save(fig, "W3_sky")


def w4_beam():
    alt, az = np.meshgrid(np.linspace(0.5, 90, 180), np.linspace(0, 360, 361))
    c3 = SkyCoord("22h14m25.54s", "-17d01m40.3s"); ca = SkyCoord("13h25m27.6s", "-43d01m09s")
    freqs = [108, 145, 161, 217]
    fig, axs = plt.subplots(2, 4, figsize=(15, 8.6), subplot_kw={"projection": "polar"},
                            gridspec_kw={"wspace": .35, "hspace": .35})
    for row, (cal, t, dl, name) in enumerate([(c3, T3, D3, "3C444 scan, 07:04 UT"), (ca, TA, DA, "Cen A scan, 01:02 UT")]):
        ac, zc = altaz(cal, t); as_, zs = altaz(sun_at(t), t)
        for ax, f in zip(axs[row], freqs):
            p = tile_power(alt, az, f * 1e6, dl)
            p0 = tile_power(np.array([ac]), np.array([zc]), f * 1e6, dl)[0]
            db = 10 * np.log10(np.maximum(p / p0, 1e-4))
            ax.set_theta_zero_location("N"); ax.set_theta_direction(-1); ax.set_rlim(0, 90)
            m = ax.pcolormesh(np.radians(az), 90 - alt, db, vmin=-30, vmax=0, cmap="viridis", shading="auto", rasterized=True)
            ax.set_rticks([]); ax.set_xticks(np.radians([0, 90, 180, 270])); ax.set_xticklabels(["N", "E", "S", "W"])
            ax.plot(np.radians(zc), 90 - ac, "o", mfc="none", mec="w", ms=12, mew=2)
            ax.plot(np.radians(zs), 90 - as_, "*", color=SUN, ms=16, mec="k")
            ps = 100 * tile_power(np.array([as_]), np.array([zs]), f * 1e6, dl)[0] / p0
            ax.set_title(f"{name.split(',')[0]}, {f} MHz\nSun gets {ps:.2g} %" if ps < 1 else
                         f"{name.split(',')[0]}, {f} MHz\nSun gets {ps:.0f} %", pad=10, fontsize=10)
    fig.colorbar(m, ax=axs, shrink=.6, label="tile response, dB below the calibrator")
    fig.suptitle("Rough tile beam (white circle: calibrator, star: Sun). Top: 3C444 pointing. Bottom: Cen A pointing.")
    save(fig, "W4_beam")


def w5_summary():
    fig, ax = plt.subplots(figsize=(9, 4.4))
    shade(ax)
    ax.plot(MHZ, G3 / GA, "o-", color=C3, label="bandpass gain, 3C444 / Cen A")
    ax.plot(IMG_F, IMG_SUN / IMG_3C, "*", color=SUN, ms=15, mec="k", label="Sun / 3C444 in the 3C444 scan image")
    ax.axhline(1, color="k", lw=.6)
    ax.set_yscale("log"); ax.set_xlabel("frequency (MHz)"); ax.set_ylabel("ratio")
    ax.set_title("Calibration fails exactly where the Sun outshines 3C444")
    ax.legend(loc="upper left", frameon=False); ax.set_ylim(.1, 60)
    save(fig, "W5_summary")


if __name__ == "__main__":
    w1_gains(); w2_raw(); w3_sky(); w4_beam(); w5_summary()
    print("written to", OUT)
