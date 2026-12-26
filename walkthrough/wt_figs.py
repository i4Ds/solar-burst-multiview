"""Illustrations for walkthrough sections B2.4 (smearing, quack) and B2.5 (reset of flags).

Used by the notebook (with wt.table, casatools) and by scripts/dec4_walkthrough_figs3.py (with
casacore.tables.table) for the figures in docs/paircars-walkthrough-dec4.md. Each function takes the
table class to use as `table`, so both read the data the same way.
"""
import matplotlib.pyplot as plt
import numpy as np

import wt

C = 299792458.0
OMEGA_E = 7.2921159e-5      # rad/s, Earth rotation
NBL = 8256                  # rows per time step: 128 tiles, 8128 cross + 128 auto


def time_steps(ms, table, idx):
    """Per time step in idx: (time s, flag fraction, mean |(XX+YY)/2| on 10-100 m baselines, flagged or not)."""
    t = table(ms, ack=False)
    out = []
    for i in idx:
        r0 = int(i) * NBL
        tim = t.getcol("TIME", r0, NBL)[0]
        fl = t.getcol("FLAG", r0, NBL)
        d = t.getcol("DATA", r0, NBL)
        uvw = t.getcol("UVW", r0, NBL)
        b = np.hypot(uvw[:, 0], uvw[:, 1])
        m = (b > 10) & (b < 100)
        out.append((tim, fl.mean(), np.abs(0.5 * (d[m][:, :, 0] + d[m][:, :, 3])).mean()))
    t.close()
    return np.array(out)


def fig_smearing(ms, table, freq_mhz=98.0, psf_arcsec=310.0):
    """B2.4: (a) uv plane of one snapshot, (b) zoom on the longest baseline's track over the scan,
    (c) peak brightness kept vs averaging time, (d) vs channel width.
    Both curves use the region P-AIRCARS protects (fov = 2 solar diameters, calc_sun_dia) and are scaled so
    that 10 % loss falls where P-AIRCARS's own formulas put it (calibration.py 699 and 740):
    bandwidth  kept = 1/sqrt(1 + (dnu/nu * fov/psf)^2)                 (the P-AIRCARS formula itself)
    time       kept = 1/sqrt(1 + (0.484 * 2 pi B/lambda * omega_E * dt * fov)^2)  (10 % at P-AIRCARS's dt)"""
    lam = C / (freq_mhz * 1e6)
    fov = 2 * 60 * (32 + 2.2 * (freq_mhz / 1e3) ** -0.6)         # arcsec, 2 x P-AIRCARS calc_sun_dia
    fov_rad = np.radians(fov / 3600)
    t = table(ms, ack=False)
    n = t.nrows() // NBL
    uvw0 = t.getcol("UVW", 0, NBL)
    a1 = t.getcol("ANTENNA1", 0, NBL); a2 = t.getcol("ANTENNA2", 0, NBL)
    b = np.hypot(uvw0[:, 0], uvw0[:, 1])
    k = int(np.argmax(b))
    track = np.array([t.getcol("UVW", i * NBL + k, 1)[0] for i in range(n)]) / lam
    t.close()
    bmax = b[k] / lam

    fig, ax = plt.subplots(1, 4, figsize=(19, 4.6))
    a = ax[0]
    cross = a1 != a2
    a.plot(uvw0[cross, 0] / lam, uvw0[cross, 1] / lam, ",", color="0.6", rasterized=True)
    a.plot(-uvw0[cross, 0] / lam, -uvw0[cross, 1] / lam, ",", color="0.6", rasterized=True)
    a.plot(track[:, 0], track[:, 1], "-", color="tab:red", lw=3)
    a.add_patch(plt.Rectangle((track[:, 0].min() - 15, track[:, 1].min() - 15),
                              np.ptp(track[:, 0]) + 30, np.ptp(track[:, 1]) + 30, fill=False, ec="tab:red"))
    a.set_aspect("equal"); a.set_xlabel("u (wavelengths)"); a.set_ylabel("v (wavelengths)")
    a.set_title("(a) uv plane: every baseline, one 0.5 s step\nred: longest baseline over the scan")

    a = ax[1]
    a.plot(track[:, 0], track[:, 1], ".", color="0.5", ms=3, label="one point per 0.5 s", rasterized=True)
    a.plot(track[:4, 0], track[:4, 1], "o-", color="tab:blue", ms=5, label="2 s: averaged into one point")
    a.plot(track[:20, 0], track[:20, 1], "-", color="tab:orange", lw=3, alpha=0.6, label="10 s: one image")
    d2 = np.hypot(*(track[4, :2] - track[0, :2]))
    a.text(0.97, 0.05, f"2 s = {d2:.2f} wavelengths: far below the\n~1000 wavelengths that set the resolution",
           transform=a.transAxes, ha="right", fontsize=8)
    a.set_xlabel("u (wavelengths)"); a.set_ylabel("v (wavelengths)")
    a.set_title(f"(b) zoom: the {b[k]:.0f} m baseline moves\n{np.hypot(*(track[-1, :2] - track[0, :2])):.0f} wavelengths in {n * 0.5:.0f} s")
    a.legend(fontsize=8)

    def kept(x):
        return 1 / np.sqrt(1 + x ** 2)

    a = ax[2]
    dt = np.logspace(-0.5, 3.5, 300)
    a.semilogx(dt, kept(0.484 * 2 * np.pi * bmax * OMEGA_E * dt * fov_rad), "k")
    dt10 = 1 / (2 * np.pi * bmax * OMEGA_E * fov_rad)
    a.axhline(0.9, color="tab:red", ls="--", lw=1); a.text(0.4, 0.91, "10 % loss", color="tab:red", fontsize=9)
    for x, lbl in ((0.5, "recorded 0.5 s"), (2, "used 2 s"), (10, "one image, 10 s"), (dt10, f"P-AIRCARS limit {dt10:.0f} s")):
        a.axvline(x, color="tab:blue", lw=1); a.text(x * 1.1, 0.55, lbl, rotation=90, color="tab:blue", fontsize=9)
    a.set_ylim(0.5, 1.02); a.set_xlabel("averaging time (s)"); a.set_ylabel("peak brightness kept")
    a.set_title(f"(c) time smearing at the edge of a {fov / 60:.0f}′ region\n(longest baseline, {freq_mhz:.0f} MHz)")

    a = ax[3]
    dnu = np.logspace(-2, 1.5, 300)       # MHz
    a.semilogx(dnu * 1e3, kept(dnu / freq_mhz * fov / psf_arcsec), "k")
    dnu10 = np.sqrt(1 / 0.81 - 1) * psf_arcsec / fov * freq_mhz
    a.axhline(0.9, color="tab:red", ls="--", lw=1)
    for x, lbl in ((40, "recorded 40 kHz"), (160, "fine channel 160 kHz"), (1280, "coarse channel 1.28 MHz"),
                   (dnu10 * 1e3, f"P-AIRCARS limit {dnu10:.1f} MHz")):
        a.axvline(x, color="tab:blue", lw=1); a.text(x * 1.1, 0.55, lbl, rotation=90, color="tab:blue", fontsize=9)
    a.set_ylim(0.5, 1.02); a.set_xlabel("channel width (kHz)"); a.set_ylabel("peak brightness kept")
    a.set_title(f"(d) bandwidth smearing, same region\n(PSF {psf_arcsec:.0f}″)")
    fig.tight_layout()
    return fig


def fig_quack(ms, table, n_end=14):
    """B2.4: short-baseline amplitude and flags at the start and end of the Sun scan, with the 4 s that
    P-AIRCARS flags (quack) and the 4.5 s that get_timeranges leaves out."""
    t = table(ms, ack=False); n = t.nrows() // NBL; t.close()
    step = 0.5
    idx = list(range(n_end)) + list(range(n - n_end, n))
    s = time_steps(ms, table, idx)
    t0 = s[0, 0] - step / 2
    fig, ax = plt.subplots(1, 2, figsize=(13, 3.8), sharey=True)
    for a, part, edge in ((ax[0], s[:n_end], "start"), (ax[1], s[n_end:], "end")):
        x = part[:, 0] - t0
        flagged = part[:, 1] > 0.99
        a.plot(x, part[:, 2], "-", color="0.6")
        a.plot(x[~flagged], part[~flagged, 2], "o", color="k", ms=5, label="kept by the archive")
        a.plot(x[flagged], part[flagged, 2], "s", color="tab:red", ms=7, label="flagged by the archive (whole step)")
        if edge == "start":
            a.axvspan(0, 4, color="tab:orange", alpha=0.25, label="P-AIRCARS quack: 4 s flagged")
            a.axvspan(4, 4.5, color="tab:orange", alpha=0.1, label="+0.5 s left out by get_timeranges")
        else:
            end = n * step
            a.axvspan(end - 4, end, color="tab:orange", alpha=0.25)
            a.axvspan(end - 4.5, end - 4, color="tab:orange", alpha=0.1)
        a.set_xlabel("seconds since the first time step in the MS")
        a.set_title(f"{edge} of the Sun scan (one point = one 0.5 s step)")
    ax[0].set_ylabel("raw |(XX+YY)/2|, 10–100 m")
    ax[0].legend(fontsize=8, loc="upper right")
    fig.tight_layout()
    return fig


def fig_reset(ms_raw, ms_reset, table):
    """B2.5: flag fraction per tile and per time step, before and after reset_weights_and_flags.
    ms_reset may be None (doc figure): the reset sets every flag to False, so 'after' is zero."""
    def per_tile_and_time(ms):
        t = table(ms, ack=False)
        a1 = t.getcol("ANTENNA1"); a2 = t.getcol("ANTENNA2")
        fl = t.getcol("FLAG").mean(axis=(1, 2))
        t.close()
        nt = 128
        tile = (np.bincount(a1, fl, nt) + np.bincount(a2, fl, nt)) / (np.bincount(a1, None, nt) + np.bincount(a2, None, nt))
        return tile, fl.reshape(-1, NBL).mean(1)

    tile0, time0 = per_tile_and_time(ms_raw)
    if ms_reset is not None:
        tile1, time1 = per_tile_and_time(ms_reset)
    else:
        tile1, time1 = np.zeros_like(tile0), np.zeros_like(time0)
    fig, ax = plt.subplots(1, 2, figsize=(14, 3.8))
    a = ax[0]
    bad = tile0 > 0.5
    a.bar(np.arange(128), tile0, color=np.where(bad, "tab:red", "0.6"), width=0.8,
          label=f"before: {bad.sum()} tiles fully flagged (red); every other tile {np.median(tile0):.0%},\n"
                "its baselines to those tiles")
    a.plot(np.arange(128), tile1, "-", color="tab:blue", lw=2, label="after the reset: nothing flagged")
    a.set_ylim(0, 1.4); a.legend(fontsize=8, loc="upper left")
    a.set_xlabel("tile index in the MS"); a.set_ylabel("fraction flagged")
    a.set_title("per tile: the broken tiles are back in the data")
    a = ax[1]
    x = np.arange(len(time0)) * 0.5
    a.plot(x, time0, "-", color="0.4", label=f"before: {time0.mean():.1%} of all data")
    a.plot(x, time1, "-", color="tab:blue", lw=2, label=f"after: {time1.mean():.1%}")
    a.set_xlabel("seconds since the first time step"); a.set_ylabel("fraction flagged")
    a.set_title("per 0.5 s step: the bad first and last steps are unflagged too\n(quack flags them again later, B2.4)")
    a.legend(fontsize=8, loc="center right")
    fig.tight_layout()
    return fig


def _uv_at(ms, table, dt_s):
    """uvw (m) of every cross baseline at the first time step of the MS shifted by dt_s seconds,
    from the tile positions and the phase centre (matches the MS UVW to < 1 m)."""
    from astropy.time import Time
    pos = table(ms + "/ANTENNA", ack=False).getcol("POSITION")
    ra, dec = table(ms + "/FIELD", ack=False).getcol("PHASE_DIR")[0, 0]
    t = table(ms, ack=False)
    a1 = t.getcol("ANTENNA1", 0, NBL); a2 = t.getcol("ANTENNA2", 0, NBL); t0 = t.getcol("TIME", 0, 1)[0]
    t.close()
    m = a1 != a2
    X, Y, Z = (pos[a1[m]] - pos[a2[m]]).T
    out = []
    for dt in np.atleast_1d(dt_s):
        H = Time((t0 + dt) / 86400, format="mjd", scale="utc").sidereal_time("apparent", "greenwich").rad - ra
        u = np.sin(H) * X + np.cos(H) * Y
        v = -np.sin(dec) * np.cos(H) * X + np.sin(dec) * np.sin(H) * Y + np.cos(dec) * Z
        out.append((u, v))
    return np.array(out)          # (samples, 2, baselines)


def _dirty(us, vs, umid, vmid, l0, m0, half_arcmin=12, n=81):
    """Dirty image of a 1 Jy point source at (l0, m0) (radians) on a window around it.
    us, vs: (samples, baselines) in wavelengths, averaged into one visibility per baseline;
    umid, vmid: where the averaged visibility is put (the middle sample). Peak 1 when nothing smears."""
    vis = np.exp(-2j * np.pi * (us * l0 + vs * m0)).mean(0)
    ax = np.radians(np.linspace(-half_arcmin, half_arcmin, n) / 60)
    L, M = np.meshgrid(l0 + ax, m0 + ax)
    img = np.zeros(L.size)
    for i in range(0, len(vis), 1500):
        s = slice(i, i + 1500)
        img += np.real(np.exp(2j * np.pi * (np.outer(L.ravel(), umid[s]) + np.outer(M.ravel(), vmid[s]))) @ vis[s])
    return (img / len(vis)).reshape(n, n)


def fig_smearing_sim(ms, table, freq_mhz=98.0, r_arcmin=41.0):
    """B2.4: what smearing does to a point source, simulated with this observation's baselines.
    Top: averaging over channel width (radial streak). Bottom: averaging over time (arc around the centre).
    A 1 Jy point source at the centre and one r_arcmin away (the edge of the region P-AIRCARS protects)."""
    lam0 = C / (freq_mhz * 1e6)
    pa = np.radians(45)
    l0, m0 = np.radians(r_arcmin / 60) * np.sin(pa), np.radians(r_arcmin / 60) * np.cos(pa)
    base = _uv_at(ms, table, [0.0])[0] / lam0
    rows = [("channel width", [0.16, 3.0, 30.0], "MHz"), ("averaging time", [2.0, 98.0, 14400.0], "s")]
    fig, ax = plt.subplots(2, 4, figsize=(17, 8.6))
    ref = _dirty(base[0][None], base[1][None], base[0], base[1], 0.0, 0.0)
    for r, (what, vals, unit) in enumerate(rows):
        a = ax[r, 0]
        ext = [-12, 12, -12, 12]
        a.imshow(ref, origin="lower", extent=ext, cmap="jet", vmin=-0.2, vmax=1)
        a.set_title("source at the centre:\nnever smeared", fontsize=10)
        a.set_xlabel("arcmin"); a.set_ylabel(f"{what}\n\narcmin")
        for c, val in enumerate(vals):
            if unit == "MHz":
                f = freq_mhz + np.linspace(-val / 2, val / 2, 15)
                us = np.array([base[0] * ff / freq_mhz for ff in f]); vs = np.array([base[1] * ff / freq_mhz for ff in f])
            else:
                uv = _uv_at(ms, table, np.linspace(-val / 2, val / 2, 41 if val > 1000 else 5)) / lam0
                us, vs = uv[:, 0], uv[:, 1]
            img = _dirty(us, vs, us[len(us) // 2], vs[len(vs) // 2], l0, m0)
            a = ax[r, c + 1]
            a.imshow(img, origin="lower", extent=ext, cmap="jet", vmin=-0.2, vmax=1)
            a.annotate("", xy=(-9 * np.sin(pa), -9 * np.cos(pa)), xytext=(-5 * np.sin(pa), -5 * np.cos(pa)),
                       arrowprops=dict(arrowstyle="->", color="w"))
            a.text(-11, -11, "towards the centre", color="w", fontsize=8)
            lbl = f"{val / 3600:g} h" if unit == "s" and val >= 3600 else f"{val:g} {unit}"
            a.set_title(f"{what} {lbl}: peak kept {img.max():.2f}", fontsize=10)
            a.set_xlabel("arcmin")
    fig.suptitle(f"A point source {r_arcmin:.0f}′ from the image centre, imaged with this observation's baselines "
                 f"({freq_mhz:.0f} MHz). Columns: what is used, the P-AIRCARS limit, and an exaggerated value.\n"
                 "Top: averaging over frequency stretches it along the line to the centre. "
                 "Bottom: averaging over time stretches it along a circle around the centre.", fontsize=11)
    fig.tight_layout()
    return fig


def fig_cena(prefix, mhz=None, title=None):
    """B3.7: Cen A imaged with wsclean (a check, P-AIRCARS does not image the calibrator). prefix[c] is the
    wsclean -name stem; expects <stem>_CORRECTED (all baselines), <stem>_CORRUV (36-973 lambda) and
    <stem>_MODEL (MODEL_DATA, 36-973 lambda) images. Returns the figure and per-channel numbers."""
    from astropy.io import fits
    from astropy.wcs import WCS
    try:
        from matplotlib.colors import AsinhNorm
    except ImportError:                              # matplotlib < 3.6 (P-AIRCARS env on calculon)
        from matplotlib.colors import SymLogNorm

        def AsinhNorm(linear_width, vmin, vmax):
            return SymLogNorm(linthresh=linear_width, vmin=vmin, vmax=vmax, base=10)
    from matplotlib.patches import Ellipse, Rectangle

    def load(c, what, kind="image"):
        h = fits.open(f"{prefix[c]}_{what}-{kind}.fits")[0]
        return h.data[0, 0], h.header

    def cena_flux(img, hdr, r_deg=2.0):
        """Sum within r_deg of the centre (Jy/beam -> Jy, divided by the beam area in pixels)."""
        n = img.shape[0]; y, x = np.mgrid[:n, :n] - n // 2
        pix = abs(hdr["CDELT1"])
        beam = np.pi * hdr["BMAJ"] * hdr["BMIN"] / (4 * np.log(2)) / pix ** 2
        return img[np.hypot(x, y) * pix < r_deg].sum() / beam

    chans = wt.CASE["chans"]
    mhz = mhz or {c: float(wt.CH[c].split()[0]) for c in chans}
    fig = plt.figure(figsize=(22, 9))
    rows = []
    for r, c in enumerate(chans):
        dat, h = load(c, "CORRECTED"); duv, _ = load(c, "CORRUV"); mod, _ = load(c, "MODEL")
        res, _ = load(c, "CORRUV", "residual")
        wcs = WCS(h).celestial
        n = dat.shape[0]
        rms = 1.4826 * np.median(np.abs(res - np.median(res)))
        rows.append((c, dat.max(), duv.max(), mod.max(), cena_flux(dat, h, 5), cena_flux(duv, h, 5), cena_flux(mod, h, 5), rms))
        zoom = 300                                    # +-5 deg
        sl = slice(n // 2 - zoom, n // 2 + zoom)
        norm = AsinhNorm(linear_width=3 * rms, vmin=-3 * rms, vmax=dat[sl, sl].max())
        a = fig.add_subplot(2, 5, 5 * r + 1, projection=wcs)
        a.imshow(dat, origin="lower", cmap="jet", norm=norm, rasterized=True)
        a.add_patch(Rectangle((n // 2 - zoom, n // 2 - zoom), 2 * zoom, 2 * zoom, fill=False, ec="c"))
        a.set_title(f"{mhz[c]} MHz: whole field, 27° × 27°\n(all baselines)", fontsize=10)
        a.coords[0].set_axislabel("RA"); a.coords[1].set_axislabel("Dec")
        panels = ((dat, "calibrated data, all baselines"), (duv, "calibrated data, 36–973 λ only"),
                  (mod, "GLEAM-X model, 36–973 λ"), (res, "residual of the 36–973 λ image"))
        for k, (img, ttl) in enumerate(panels):
            a = fig.add_subplot(2, 5, 5 * r + 2 + k, projection=wcs[sl, sl])
            last = k == 3
            im = a.imshow(img[sl, sl], origin="lower", cmap="RdBu_r" if last else "jet", rasterized=True,
                          norm=None if last else norm, vmin=-8 * rms if last else None, vmax=8 * rms if last else None)
            a.set_title(f"{mhz[c]} MHz: {ttl}\n(zoom ±5°)", fontsize=10)
            a.coords[0].set_axislabel("RA"); a.coords[1].set_axislabel(" ")
            a.add_patch(Ellipse((40, 40), h["BMIN"] / abs(h["CDELT1"]), h["BMAJ"] / abs(h["CDELT1"]),
                                angle=-h["BPA"], fc="none", ec="c" if not last else "k"))
            if k in (0, 3):
                plt.colorbar(im, ax=a, fraction=0.046, pad=0.02).set_label("Jy/beam" if k == 0 else "Jy/beam (±8σ)")
    fig.suptitle((title or "B3.7  Cen A, 4 Dec 2015 03:56:39–03:57:11 UT (32 s)") + ", imaged with wsclean from the pipeline's calibrator data "
                 "(Stokes I, Briggs 0, not corrected for the primary beam; same colour scale in the first four columns).\n"
                 "A check made for this document; P-AIRCARS itself does not image the calibrator. The model only covers "
                 "36–973 λ (112–3000 m): the short baselines also see the extended lobes, which the model leaves out.", fontsize=11)
    fig.tight_layout()
    return fig, rows


def _freqs(ms, table):
    t = table(ms + "/SPECTRAL_WINDOW", ack=False)
    f = t.getcol("CHAN_FREQ")[0] / 1e6
    t.close()
    return f


def _read_step(t, i, cols=("DATA", "FLAG")):
    """One time step (8256 rows) of an MS; cross-correlations only."""
    r0 = int(i) * NBL
    a1 = t.getcol("ANTENNA1", r0, NBL)
    a2 = t.getcol("ANTENNA2", r0, NBL)
    s = a1 != a2
    uvw = t.getcol("UVW", r0, NBL)[s]
    out = {c: t.getcol(c, r0, NBL)[s] for c in cols}
    out["b"] = np.hypot(uvw[:, 0], uvw[:, 1])
    out["time"] = t.getcol("TIME", r0, 1)[0]
    return out


def fig_b2_1(sun_meta, cal_meta):
    """B2.1: what the two metafits files hold (tile positions and flags, DELAYS, header values)."""
    from astropy.io import fits
    from matplotlib.patches import Rectangle
    RED, BLUE = "tab:red", "tab:blue"
    hs, hc = fits.getheader(sun_meta), fits.getheader(cal_meta)
    ts, tc = fits.getdata(sun_meta, 1), fits.getdata(cal_meta, 1)
    xx = ts["Pol"] == "X"
    names = ts["TileName"][xx]
    east, north = ts["East"][xx], ts["North"][xx]
    bad_s = set(ts["TileName"][ts["Flag"] == 1]); bad_c = set(tc["TileName"][tc["Flag"] == 1])

    fig = plt.figure(figsize=(14, 5.4))
    gs = fig.add_gridspec(2, 4, width_ratios=[1.3, 0.75, 0.55, 1.45], height_ratios=[1, 1], wspace=0.32, hspace=0.45)
    ax = fig.add_subplot(gs[:, 0])
    ok = np.array([n not in bad_c for n in names])
    ax.plot(east[ok], north[ok], "o", ms=4, color="0.6", label=f"good in both ({ok.sum()} tiles)")
    both = np.array([n in bad_s and n in bad_c for n in names])
    only = np.array([n in bad_c and n not in bad_s for n in names])
    ax.plot(east[both], north[both], "s", ms=6, color=RED, label=f"flagged in both metafits ({both.sum()})")
    ax.plot(east[only], north[only], "D", ms=7, color="tab:orange",
            label=f"flagged in {wt.CASE['cal_name']} only ({', '.join(n.replace('Tile', '') for n in names[only]) or 'none'})")
    for e, n, nm in zip(east[both | only], north[both | only], names[both | only]):
        ax.annotate(nm.replace("Tile", ""), (e, n), xytext=(4, 3), textcoords="offset points", fontsize=8.5)
    ax.set_aspect("equal"); ax.set_xlabel("East (m)"); ax.set_ylabel("North (m)")
    ax.set_title("(a) TILEDATA: tile positions and the Flag column")
    ax.set_ylim(-1150, 2350)
    ax.legend(fontsize=8, loc="upper left")
    ce, cn = np.median(east), np.median(north)
    ax.add_patch(Rectangle((ce - 150, cn - 150), 300, 300, fill=False, ec="0.3", lw=0.8))
    ax.text(ce + 160, cn + 160, "(b)", fontsize=8.5)
    ins = fig.add_subplot(gs[0, 1])
    ins.plot(east[ok], north[ok], "o", ms=2.5, color="0.6")
    ins.plot(east[both], north[both], "s", ms=4, color=RED); ins.plot(east[only], north[only], "D", ms=4, color="tab:orange")
    ins.set_xlim(ce - 150, ce + 150); ins.set_ylim(cn - 150, cn + 150); ins.set_aspect("equal")
    ins.set_xlabel("East (m)"); ins.set_ylabel("North (m)")
    ins.set_title("(b) Zoom on the dense core\n(300 m × 300 m box in a)", fontsize=9)

    for k, (h, nm) in enumerate(((hs, "Sun"), (hc, wt.CASE["cal_name"]))):
        ax = fig.add_subplot(gs[k, 2])
        dl = np.array([int(v) for v in h["DELAYS"].split(",")]).reshape(4, 4)
        ax.imshow(dl, cmap="Greens", vmin=0, vmax=30)
        for (i, j), v in np.ndenumerate(dl):
            ax.text(j, i, str(v), ha="center", va="center", fontsize=9)
        ax.set_xticks([]); ax.set_yticks([])
        ax.set_title(f"({'c' if k == 0 else 'd'}) {nm}: DELAYS\nalt {h['ALTITUDE']:.1f}°, az {h['AZIMUTH']:.0f}°",
                     fontsize=9)
    ax = fig.add_subplot(gs[:, 3]); ax.set_axis_off()
    rows = [("", "Sun", wt.CASE["cal_name"]),
            ("obsid", wt.CASE["sun_obs"], wt.CASE["cal_obs"]),
            ("DATE-OBS (UT)", hs["DATE-OBS"][11:], hc["DATE-OBS"][11:]),
            ("EXPOSURE (s)", hs["EXPOSURE"], hc["EXPOSURE"]),
            ("ATTEN_DB (dB)", hs["ATTEN_DB"], hc["ATTEN_DB"]),
            ("INTTIME (s)", hs["INTTIME"], hc["INTTIME"]),
            ("FINECHAN (kHz)", hs["FINECHAN"], hc["FINECHAN"]),
            ("QUACKTIM (s)", hs["QUACKTIM"], hc["QUACKTIM"]),
            ("CALIBRAT", hs["CALIBRAT"], hc["CALIBRAT"]),
            ("flagged tiles", len(bad_s), len(bad_c)),
            ("coarse channels", "24 (62–188)", "same")]
    tab = ax.table(cellText=[[str(c) for c in r] for r in rows[1:]], colLabels=rows[0], loc="center",
                   cellLoc="left", colWidths=[0.4, 0.3, 0.3])
    tab.auto_set_font_size(False); tab.set_fontsize(9); tab.scale(1, 1.45)
    for (r, c), cell in tab.get_celld().items():
        if r in (4,) and c > 0:
            cell.set_facecolor("#fde2c4")
        if r == 9 and c > 0:
            cell.set_facecolor("#f8d0d0")
    ax.set_title("(e) Header values (PRIMARY HDU)")
    ax.text(0.0, 0.08, "ATTEN_DB sets the flux scale (B3.6).\nFINECHAN is the correlator's 40 kHz;\n"
            f"the MS holds {wt.CASE.get('ms_khz', 160)} kHz after averaging.\nThe 16 DELAYS steer the tile's beam: one per dipole\n"
            "(4 × 4 grid), in steps of the beamformer delay.",
            transform=ax.transAxes, fontsize=8.5, va="top")
    axn = fig.add_subplot(gs[1, 1]); axn.set_axis_off()
    axn.text(0, 0.9, f"{len(names)} tiles, 2 inputs (X, Y) each:\n{len(ts)} rows in TILEDATA.\n"
             "Flag = 1 on both inputs\nmarks a broken tile.", fontsize=8.5, va="top")
    fig.suptitle("B2.1. The two metafits files: what P-AIRCARS reads from them", y=1.0)
    return fig


def ms_overview(ms, table):
    t = table(ms, ack=False)
    n = t.nrows()
    tim = np.unique(t.getcol("TIME"))
    nchunk = n // NBL
    flc = None; frac_t = []
    for i in range(nchunk):
        fl = t.getcol("FLAG", i * NBL, NBL)
        m = fl.mean(axis=(0, 2)); flc = m if flc is None else flc + m; frac_t.append(fl.mean())
    t.close()
    return dict(n=n, times=tim, flag_chan=flc / nchunk, flag_t=np.array(frac_t))


def fig_b2_2(sun_ms, cal_ms, table):
    """B2.2: one DATA cell, the time steps, the table shape and the flags per channel of the two MS."""
    BLUE = "tab:blue"
    f = _freqs(sun_ms, table)
    sun, cal = ms_overview(sun_ms, table), ms_overview(cal_ms, table)
    t = table(sun_ms, ack=False)
    r = _read_step(t, 100, ("DATA", "FLAG", "ANTENNA1", "ANTENNA2"))
    t.close()
    good = ~r["FLAG"].any(axis=(1, 2))
    if not good.any():                       # every row has some flagged channels (e.g. the coarse-channel edges)
        good = r["FLAG"].mean(axis=(1, 2)) < 0.5
    cand = np.flatnonzero(good & (r["b"] > 30) & (r["b"] < 40))
    k = cand[0] if cand.size else int(np.flatnonzero(good)[np.argmin(np.abs(r["b"][good] - 35))])
    cell = np.abs(r["DATA"][k])
    t0 = min(sun["times"][0], cal["times"][0])

    fig = plt.figure(figsize=(13, 4.8))
    gs = fig.add_gridspec(2, 3, width_ratios=[1.05, 1.25, 1.1], height_ratios=[1, 1], wspace=0.38, hspace=0.6)
    ax = fig.add_subplot(gs[:, 0])
    im = ax.imshow(cell, aspect="auto", cmap="viridis", origin="upper")
    ax.set_xticks(range(4), ["XX", "XY", "YX", "YY"])
    step = max(1, len(f) // 16)
    ax.set_yticks(range(0, len(f), step), [f"{v:.2f}" for v in f[::step]], fontsize=8)
    ax.set_ylabel("channel (MHz)")
    a1, a2 = r["ANTENNA1"][k], r["ANTENNA2"][k]
    dts = np.median(np.diff(sun["times"]))
    ax.set_title(f"(a) One DATA cell of the Sun MS:\nrow = tiles {a1}–{a2} ({r['b'][k]:.0f} m), one {dts:g} s step\n"
                 f"{len(f)} channels × 4 correlations", fontsize=9)
    fig.colorbar(im, ax=ax, fraction=0.06, pad=0.03).set_label("|V| (correlator units)")

    ax = fig.add_subplot(gs[0, 1])
    for k_, (d, nm, col, y) in enumerate(((sun, f"Sun {wt.CASE['sun_obs']}", "tab:orange", 1), (cal, f"{wt.CASE['cal_name']} {wt.CASE['cal_obs']}", BLUE, 0))):
        tt = (d["times"] - t0) / 60
        ax.vlines(tt, y - 0.35, y + 0.35, color=col, lw=0.4, rasterized=True)
        ax.text(tt[-1] + 0.15, y, f"{nm}\n{len(tt)} steps × {np.median(np.diff(d['times'])):.1f} s",
                va="center", fontsize=8.5)
    ax.set_ylim(-0.7, 1.7); ax.set_yticks([])
    if wt.CASE["sun_obs"] == "1133236216":
        ax.set_xlim(-0.2, 11.5)
    from astropy.time import Time
    ax.set_xlabel(f"minutes after {Time(t0 / 86400, format='mjd').isot[11:19]} UT")
    ax.set_title("(b) Time steps in the two MS (one line each)")

    ax = fig.add_subplot(gs[1, 1])
    ax.set_axis_off()
    txt = (f"Sun MS: {sun['n']:,} rows\n   = {len(sun['times'])} time steps × {NBL} rows\n"
           f"{wt.CASE['cal_name']} MS: {cal['n']:,} rows\n   = {len(cal['times'])} time steps × {NBL} rows\n"
           f"{NBL} = 8128 tile pairs + 128 autocorrelations\n"
           "Columns: DATA, FLAG, UVW, TIME, ANTENNA1/2, WEIGHT …\n"
           "Calibration adds MODEL_DATA, CORRECTED_DATA (B1).")
    ax.text(0, 1, txt, va="top", fontsize=8.8)
    ax.set_title("(c) Table shape", loc="left")

    ax = fig.add_subplot(gs[:, 2])
    w = 0.07
    w = 0.45 * np.median(np.diff(f))
    fc = _freqs(cal_ms, table)
    ax.bar(f - w / 2, 100 * sun["flag_chan"], w, color="tab:orange", label="Sun (raw, archive flags)")
    ax.bar(fc + w / 2, 100 * cal["flag_chan"], w, color=BLUE, label=wt.CASE.get("cal_label", "Cen A (our copy, 4 channels flagged)"))
    ax.axvline(0.5 * (f[len(f) // 2 - 1] + f[len(f) // 2]), color="k", lw=0.8, ls=":")
    ax.set_xlabel("channel (MHz)"); ax.set_ylabel("flagged (%)")
    ax.set_ylim(0, 110)
    ax.set_title("(d) Flagged fraction per channel")
    ax.legend(fontsize=8, loc="upper left")
    c0, c1 = wt.CASE["chans"]
    fig.suptitle(f"B2.2. The two measurement sets, coarse channels {c0}–{c1} ({wt.CH[c0]} and {wt.CH[c1]})", y=1.07)
    return fig


def fig_b3_1(raw_ms, split_ms, table, spw=None, tbin=3):
    """B3.1: which Cen A data the split keeps. raw_ms: the whole Cen A MS; split_ms[c]: the new MS of coarse
    channel c (76, 77)."""
    import matplotlib
    from astropy.time import Time
    from matplotlib.patches import Rectangle
    CHANS = wt.CASE["chans"]
    CH = {c: f"channel {c} ({wt.CH[c]})" for c in CHANS}
    COL = wt.COL
    spw = spw or {76: range(1, 7), 77: range(9, 15)}
    calname = wt.CASE["cal_name"]

    def hhmmss(x):
        return Time(x / 86400, format="mjd").isot[11:19]

    def read_ms(ms):
        tt = table(ms, ack=False)
        out = {k: tt.getcol(k) for k in ("ANTENNA1", "ANTENNA2", "TIME", "DATA")}
        tt.close()
        sw = table(ms + "/SPECTRAL_WINDOW", ack=False)
        out["freq"] = sw.getcol("CHAN_FREQ")[0] / 1e6
        sw.close()
        out["cross"] = out["ANTENNA1"] != out["ANTENNA2"]
        return out

    t = table(raw_ms, ack=False)
    a1, a2, tim = t.getcol("ANTENNA1"), t.getcol("ANTENNA2"), t.getcol("TIME")
    d, fl = t.getcol("DATA"), t.getcol("FLAG")
    t.close()
    sw = table(raw_ms + "/SPECTRAL_WINDOW", ack=False)
    freq = sw.getcol("CHAN_FREQ")[0] / 1e6
    sw.close()
    ut, inv = np.unique(tim, return_inverse=True)
    cr = a1 != a2
    amp = np.full((len(freq), len(ut)), np.nan)
    flg = np.zeros((len(freq), len(ut)))
    for i in range(len(ut)):
        s = (inv == i) & cr
        amp[:, i] = np.median(np.abs(d[s][..., 0]), axis=0)
        flg[:, i] = fl[s][..., 0].mean(axis=0)
    dt = np.median(np.diff(ut))
    tsp = {c: np.unique(table(split_ms[c], ack=False).getcol("TIME")) for c in CHANS}
    half = 0.5 * np.median(np.diff(tsp[CHANS[0]])) if len(tsp[CHANS[0]]) > 1 else 6.0
    keep_t = (ut >= tsp[CHANS[0]][0] - half - 0.1) & (ut <= tsp[CHANS[0]][-1] + half + 0.1)
    k0, k1 = np.where(keep_t)[0][[0, -1]]
    n_drop = k0

    fig = plt.figure(figsize=(13.5, 5.6))
    gs = fig.add_gridspec(2, 2, width_ratios=[2.3, 1], hspace=0.55, wspace=0.28)
    ax = fig.add_subplot(gs[:, 0])
    x = np.arange(len(ut) + 1) - 0.5
    y = np.arange(len(freq) + 1) - 0.5
    norm = matplotlib.colors.LogNorm(vmin=np.nanmin(amp), vmax=np.nanmax(amp))
    pm = ax.pcolormesh(x, y, amp, cmap="viridis", shading="flat", norm=norm)
    fig.colorbar(pm, ax=ax, pad=0.01, label="median amplitude |XX| over all baselines (raw units)")
    for j in range(len(freq)):
        for i in range(len(ut)):
            if flg[j, i] > 0.99:
                ax.add_patch(Rectangle((i - 0.5, j - 0.5), 1, 1, fc="none", ec="w", hatch="////", lw=0))
    # dropped time edges
    for lo, hi in ((-0.5, k0 - 0.5), (k1 + 0.5, len(ut) - 0.5)):
        ax.add_patch(Rectangle((lo, -0.5), hi - lo, len(freq), fc="white", alpha=0.55, ec="none"))
    ax.text((k0 - 1) / 2, len(freq) / 2 - 0.5, f"left out:\n{n_drop} steps\n= {n_drop * dt:.0f} s",
            ha="center", va="center", fontsize=9, color="k")
    ax.text((k1 + len(ut)) / 2, len(freq) / 2 - 0.5, f"left out:\n{len(ut) - 1 - k1} steps\n= {(len(ut) - 1 - k1) * dt:.0f} s",
            ha="center", va="center", fontsize=9, color="k")
    # kept boxes per coarse channel and the averaging bins
    for c in CHANS:
        j0, j1 = spw[c][0], spw[c][-1]
        ax.add_patch(Rectangle((k0 - 0.5, j0 - 0.5), k1 - k0 + 1, j1 - j0 + 1, fc="none", ec=COL[c], lw=2.5))
        ax.text(k1 + 0.7, (j0 + j1) / 2, f"kept:\n{CH[c]}", color=COL[c], fontsize=9, va="center", weight="bold",
                bbox=dict(fc="white", ec="none", alpha=0.8))
        for b in range(1, int(np.ceil((k1 - k0 + 1) / tbin))):
            ax.plot([k0 - 0.5 + tbin * b] * 2, [j0 - 0.5, j1 + 0.5], color=COL[c], ls="--", lw=1.2)
    kept = set(j for c in CHANS for j in spw[c])
    if len(freq) <= 16:
        for j in range(len(freq)):
            if j not in kept:
                ax.text((k0 + k1) / 2, j, "edge channel, left out", fontsize=8.5, color="w", va="center", ha="center")
    xs = max(1, len(ut) // 5); ys = max(1, len(freq) // 16)
    ax.set_xticks(np.arange(0, len(ut), xs))
    ax.set_xticklabels([hhmmss(ut[i]) for i in range(0, len(ut), xs)], rotation=0, fontsize=9)
    ax.set_yticks(range(0, len(freq), ys))
    ax.set_yticklabels([f"{f:.2f}" for f in freq[::ys]], fontsize=9)
    ax.set_xlabel(f"time (UT), one column per {dt:.0f} s step")
    ax.set_ylabel("fine channel (MHz)")
    ax.set_title(f"(a) The whole {calname} observation: {len(freq)} fine channels × {len(ut)} time steps of {dt:g} s.\n"
                 "Hatched: flagged beforehand. Boxes: the data kept. Dashed: the averaged steps.", fontsize=10)

    for k, c in enumerate(CHANS):
        v = read_ms(split_ms[c])
        ut2, inv2 = np.unique(v["TIME"], return_inverse=True)
        a = np.array([np.median(np.abs(v["DATA"][(inv2 == i) & v["cross"]][..., 0]), axis=0) for i in range(len(ut2))]).T
        axo = fig.add_subplot(gs[k, 1])
        axo.pcolormesh(np.arange(len(ut2) + 1) - 0.5, np.arange(len(v["freq"]) + 1) - 0.5, a, cmap="viridis",
                       norm=norm)
        x2 = max(1, len(ut2) // 4); y2 = max(1, len(v["freq"]) // 8)
        axo.set_xticks(range(0, len(ut2), x2))
        axo.set_xticklabels([hhmmss(u) for u in ut2[::x2]], fontsize=9)
        axo.set_yticks(range(0, len(v["freq"]), y2))
        axo.set_yticklabels([f"{f:.2f}" for f in v["freq"][::y2]], fontsize=9)
        axo.set_ylabel("MHz")
        for sp in axo.spines.values():
            sp.set_edgecolor(COL[c]); sp.set_linewidth(2)
        axo.set_title(f"({'bc'[k]}) New file for {CH[c]}:\n{len(v['freq'])} fine channels × {len(ut2)} steps of "
                      f"{np.median(np.diff(ut2)):.0f} s", fontsize=9.5)
    axo.set_xlabel("time (UT), centre of each averaged step")
    fig.suptitle(f"B3.1  The part of the {calname} observation used for calibration", fontsize=12, y=0.995)
    return fig
