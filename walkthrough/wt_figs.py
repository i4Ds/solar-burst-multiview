"""Illustrations for walkthrough sections B2.4 (smearing, quack) and B2.5 (reset of flags).

Used by the notebook (with wt.table, casatools) and by scripts/dec4_walkthrough_figs3.py (with
casacore.tables.table) for the figures in docs/paircars-walkthrough-dec4.md. Each function takes the
table class to use as `table`, so both read the data the same way.
"""
import matplotlib.pyplot as plt
import numpy as np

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
        a.imshow(ref, origin="lower", extent=ext, cmap="inferno", vmin=-0.2, vmax=1)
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
            a.imshow(img, origin="lower", extent=ext, cmap="inferno", vmin=-0.2, vmax=1)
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


def fig_cena(prefix, mhz={76: 97.28, 77: 98.56}):
    """B3.7: Cen A imaged with wsclean (a check, P-AIRCARS does not image the calibrator). prefix[c] is the
    wsclean -name stem; expects <stem>_CORRECTED (all baselines), <stem>_CORRUV (36-973 lambda) and
    <stem>_MODEL (MODEL_DATA, 36-973 lambda) images. Returns the figure and per-channel numbers."""
    from astropy.io import fits
    from astropy.wcs import WCS
    from matplotlib.colors import AsinhNorm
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

    fig = plt.figure(figsize=(22, 9))
    rows = []
    for r, c in enumerate((76, 77)):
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
        a.imshow(dat, origin="lower", cmap="inferno", norm=norm, rasterized=True)
        a.add_patch(Rectangle((n // 2 - zoom, n // 2 - zoom), 2 * zoom, 2 * zoom, fill=False, ec="c"))
        a.set_title(f"{mhz[c]} MHz: whole field, 27° × 27°\n(all baselines)", fontsize=10)
        a.coords[0].set_axislabel("RA"); a.coords[1].set_axislabel("Dec")
        panels = ((dat, "calibrated data, all baselines"), (duv, "calibrated data, 36–973 λ only"),
                  (mod, "GLEAM-X model, 36–973 λ"), (res, "residual of the 36–973 λ image"))
        for k, (img, ttl) in enumerate(panels):
            a = fig.add_subplot(2, 5, 5 * r + 2 + k, projection=wcs[sl, sl])
            last = k == 3
            im = a.imshow(img[sl, sl], origin="lower", cmap="RdBu_r" if last else "inferno", rasterized=True,
                          norm=None if last else norm, vmin=-8 * rms if last else None, vmax=8 * rms if last else None)
            a.set_title(f"{mhz[c]} MHz: {ttl}\n(zoom ±5°)", fontsize=10)
            a.coords[0].set_axislabel("RA"); a.coords[1].set_axislabel(" ")
            a.add_patch(Ellipse((40, 40), h["BMIN"] / abs(h["CDELT1"]), h["BMAJ"] / abs(h["CDELT1"]),
                                angle=-h["BPA"], fc="none", ec="c" if not last else "k"))
            if k in (0, 3):
                plt.colorbar(im, ax=a, fraction=0.046, pad=0.02).set_label("Jy/beam" if k == 0 else "Jy/beam (±8σ)")
    fig.suptitle("B3.7  Cen A, 4 Dec 2015 03:56:39–03:57:11 UT (32 s), imaged with wsclean from the pipeline's calibrator data "
                 "(Stokes I, Briggs 0, not corrected for the primary beam; same colour scale in the first four columns).\n"
                 "A check made for this document; P-AIRCARS itself does not image the calibrator. The model only covers "
                 "36–973 λ (112–3000 m): the short baselines also see the extended lobes, which the model leaves out.", fontsize=11)
    fig.tight_layout()
    return fig, rows
