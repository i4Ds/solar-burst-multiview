"""Helpers for the P-AIRCARS calibration walkthrough notebooks (4 Dec 2015 by default; configure() for other days).

Uses casatools for tables (not python-casacore, which crashes when casatools is loaded too).

Reading only: visibilities, flags, calibration tables (CASA and QuartiCal) and images, and the
plots used at every step. Nothing here calibrates; the notebook makes every calibration call itself.
"""
import glob
import os
import re

import matplotlib.pyplot as plt
import numpy as np
from astropy.io import fits
import casatools


class table:
    """Small read-only stand-in for casacore.tables.table built on casatools.table.
    python-casacore cannot be used in the same process as casatools: two copies of the casacore C++
    library, and the first table read kills the process (P-AIRCARS kernel on calculon, 12 Dec 2026).
    getcol returns the python-casacore axis order (row first)."""

    def __init__(self, path, ack=False):
        self._t = casatools.table()
        self._t.open(path)

    def nrows(self):
        return self._t.nrows()

    def getcol(self, col, startrow=0, nrow=-1):
        a = self._t.getcol(col, startrow, nrow)
        return np.ascontiguousarray(a.T) if a.ndim > 1 else a

    def colnames(self):
        return list(self._t.colnames())

    def getcell(self, col, row):
        a = self._t.getcell(col, row)
        return np.ascontiguousarray(a.T) if np.ndim(a) > 1 else a

    def close(self):
        self._t.close()

RSUN = 958.0  # arcsec, optical radius on 4 Dec 2015 (958-959")
CH = {76: "97.28 MHz", 77: "98.56 MHz"}
COL = {76: "tab:blue", 77: "tab:red"}
# What the figures and labels say about the data set. configure() switches to another day (deep dives);
# the defaults are the 4 December 2015 walkthrough.
CASE = dict(sun_obs="1133236216", cal_obs="1133236576", cal_name="Cen A", chans=(76, 77),
            date="4 Dec 2015", t0_label="03:50:00", sun_cmax=700, final_cmax=950)


def configure(rsun=None, ch=None, col=None, **case):
    """Point the helpers at another data set: rsun (arcsec), ch {coarse channel: "xx.xx MHz"},
    col {coarse channel: colour}, and CASE keys (sun_obs, cal_obs, cal_name, chans, date, ...)."""
    global RSUN
    if rsun is not None:
        RSUN = float(rsun)
    if ch is not None:
        CH.clear(); CH.update(ch)
    if col is not None:
        COL.clear(); COL.update(col)
    CASE.update(case)


# --------------------------------------------------------------------------- measurement sets
def ms_summary(ms):
    """Rows, unique times, time step, channel frequencies, columns and flag fraction per channel."""
    t = table(ms, ack=False)
    tim = np.unique(t.getcol("TIME"))
    fl = t.getcol("FLAG")
    cols = t.colnames()
    t.close()
    sw = table(ms + "/SPECTRAL_WINDOW", ack=False)
    f = sw.getcol("CHAN_FREQ")[0] / 1e6
    sw.close()
    return dict(nrow=len(fl), ntime=len(tim), dt=np.median(np.diff(tim)) if len(tim) > 1 else np.nan,
                times=tim, freq=f, flag_chan=fl.mean(axis=(0, 2)), columns=[c for c in cols if "DATA" in c])


def print_ms(ms, label=""):
    s = ms_summary(ms)
    from astropy.time import Time
    t0, t1 = Time(s["times"][[0, -1]] / 86400, format="mjd").isot
    print(f"{label or os.path.basename(ms)}: {s['nrow']} rows, {s['ntime']} times ({t0[11:22]}..{t1[11:22]}, step {s['dt']:.2f} s), "
          f"{len(s['freq'])} channels {s['freq'][0]:.3f}..{s['freq'][-1]:.3f} MHz, columns {s['columns']}")
    print("   flagged per channel (%):", np.round(100 * s["flag_chan"], 1).tolist())
    return s


def describe_ms(ms, label=""):
    """Print what a measurement set holds, in sentences."""
    from astropy.time import Time
    s = ms_summary(ms)
    t0, t1 = (x[11:19] for x in Time(s["times"][[0, -1]] / 86400, format="mjd").isot)
    f = s["freq"]
    fl = 100 * s["flag_chan"]
    print(f"{label or os.path.basename(ms)}:")
    print(f"   {s['ntime']} time steps of {s['dt']:.1f} s, centred from {t0} to {t1} UT;")
    print(f"   {len(f)} fine channels, {f[0]:.2f} to {f[-1]:.2f} MHz;")
    print(f"   {s['nrow']:,} rows (one row = one baseline in one time step);")
    full = [f"{x:.2f}" for x, y in zip(f, fl) if y > 99]
    print(f"   {fl.mean():.1f} % of the data are flagged (marked bad)"
          + (f"; fully flagged channels: {', '.join(full)} MHz." if full else "."))
    return s


def read_vis(ms, col="DATA", nmax=3_000_000):
    """Cross-correlations: data (row, chan, corr), flags, uv distance in metres, antennas, time."""
    t = table(ms, ack=False)
    n = min(t.nrows(), nmax)
    a1 = t.getcol("ANTENNA1", 0, n); a2 = t.getcol("ANTENNA2", 0, n)
    s = a1 != a2
    uvw = t.getcol("UVW", 0, n)[s]
    d = t.getcol(col, 0, n)[s]
    fl = t.getcol("FLAG", 0, n)[s]
    tim = t.getcol("TIME", 0, n)[s]
    t.close()
    return dict(d=d, fl=fl, uv=np.hypot(uvw[:, 0], uvw[:, 1]), a1=a1[s], a2=a2[s], time=tim)


def stokes_i_short(ms, col="DATA", lo=10, hi=100, nmax=3_000_000):
    """Median |(XX+YY)/2| per channel over unflagged cross-correlations with lo < |b| < hi metres.
    On these short baselines the quiet Sun is barely resolved, so this tracks its total flux."""
    v = read_vis(ms, col, nmax)
    s = (v["uv"] > lo) & (v["uv"] < hi)
    I = np.abs(0.5 * (v["d"][s][..., 0] + v["d"][s][..., 3])).astype(float)
    I[v["fl"][s][..., 0] | v["fl"][s][..., 3]] = np.nan
    return np.nanmedian(I, 0)


def xx_yy_short(ms, col="DATA", lo=10, hi=100):
    """Median Re(XX), Re(YY) over unflagged 10-100 m baselines (all channels together)."""
    v = read_vis(ms, col)
    s = (v["uv"] > lo) & (v["uv"] < hi)
    out = []
    for k in (0, 3):
        a = np.real(v["d"][s][..., k]).astype(float)
        a[v["fl"][s][..., k]] = np.nan
        out.append(np.nanmedian(a))
    return out


def amp_vs_uv(ax, ms, col="DATA", chan=2, corr=0, every=7, wavelength=None, **kw):
    """Scatter |V| against uv distance (metres, or wavelengths if wavelength is given)."""
    v = read_vis(ms, col)
    ok = ~v["fl"][:, chan, corr]
    x = v["uv"][ok][::every]
    if wavelength:
        x = x / wavelength
    ax.plot(x, np.abs(v["d"][ok, chan, corr])[::every], ",", **kw)
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("uv distance (" + ("λ" if wavelength else "m") + ")"); ax.set_ylabel(f"|{col}|")


def flag_per_antenna(ms):
    """Flag fraction per antenna, counting every row in which the antenna appears (ANTENNA1 or ANTENNA2)."""
    t = table(ms, ack=False)
    a1 = t.getcol("ANTENNA1"); a2 = t.getcol("ANTENNA2"); fl = t.getcol("FLAG").mean(axis=(1, 2))
    t.close()
    n = max(a1.max(), a2.max()) + 1
    num = np.bincount(a1, fl, n) + np.bincount(a2, fl, n)
    den = np.bincount(a1, None, n) + np.bincount(a2, None, n)
    as1 = np.bincount(a1, fl, n) / np.maximum(np.bincount(a1, None, n), 1)
    as2 = np.bincount(a2, fl, n) / np.maximum(np.bincount(a2, None, n), 1)
    return num / np.maximum(den, 1), as1, as2


def flag_chan_time(ms):
    """Flag fraction (time, channel) image, averaged over baselines and correlations."""
    t = table(ms, ack=False)
    tim = t.getcol("TIME"); fl = t.getcol("FLAG").mean(axis=2)
    t.close()
    ut, inv = np.unique(tim, return_inverse=True)
    out = np.zeros((len(ut), fl.shape[1]))
    for i in range(len(ut)):
        out[i] = fl[inv == i].mean(0)
    return ut, out


# --------------------------------------------------------------------------- calibration tables
def read_cal(path):
    """CASA caltable: gains (row, chan, pol) with flagged = nan, ANTENNA1, TIME, channel MHz."""
    t = table(path, ack=False)
    g = t.getcol("CPARAM").astype(complex); f = t.getcol("FLAG")
    ant = t.getcol("ANTENNA1"); tim = t.getcol("TIME")
    t.close()
    g[f] = np.nan
    try:
        sw = table(path + "/SPECTRAL_WINDOW", ack=False); fr = sw.getcol("CHAN_FREQ")[0] / 1e6; sw.close()
    except Exception:
        fr = None
    return dict(g=g, ant=ant, time=tim, freq=fr)


def read_dcal(path):
    """QuartiCal D table (zarr): gains (time, chan, ant, 2, 2) with flagged = nan."""
    from daskms.experimental.zarr import xds_from_zarr
    x = xds_from_zarr(f"{path.rstrip('/')}::D")[0]
    g = x.gains.values.astype(complex)
    fl = x.gain_flags.values.astype(bool)
    g[fl] = np.nan
    return g[:, :, :, 0, :].reshape(*g.shape[:3], 2, 2)


def flux_factor(J):
    """Median over baselines of 1/(|g_i||g_j|) for XX and YY: the factor applying J puts on the data."""
    out = []
    for p in (0, 1):
        f = []
        for ti in range(J.shape[0]):
            for ci in range(J.shape[1]):
                a = np.abs(J[ti, ci, :, p, p])
                o = 1 / np.outer(a, a)
                f.append(np.nanmedian(o[np.triu_indices(len(a), 1)]))
        out.append(float(np.nanmedian(f)))
    return out


# --------------------------------------------------------------------------- images
def load_image(fn, plane=0):
    h = fits.open(fn)[0]
    d = np.squeeze(h.data).astype(float)
    if d.ndim == 3:
        d = d[plane]
    return d, h.header


def image_stats(fn, plane=0):
    """Peak (Jy/beam) and flux (Jy) within 2 R_sun of the phase centre, the restoring beam, the pixel size."""
    d, h = load_image(fn, plane)
    pix = abs(h["CDELT1"]) * 3600
    bpix = np.pi * h["BMAJ"] * h["BMIN"] * 3600 ** 2 / (4 * np.log(2)) / pix ** 2
    yy, xx = np.mgrid[:d.shape[0], :d.shape[1]]
    r = np.hypot(xx - (h["CRPIX1"] - 1), yy - (h["CRPIX2"] - 1)) * pix
    return dict(peak=float(np.nanmax(d)), flux=float(np.nansum(d[r < 2 * RSUN]) / bpix),
                bmaj=h["BMAJ"] * 3600, bmin=h["BMIN"] * 3600, pix=pix)


def show_image(ax, fn, plane=0, vmin=None, vmax=None, cmap="inferno", title="", half=2.5):
    d, h = load_image(fn, plane)
    pix = abs(h["CDELT1"]) * 3600 / RSUN
    ny, nx = d.shape
    e = [(-(h["CRPIX1"] - 1) - 0.5) * pix, (nx - h["CRPIX1"] + 0.5) * pix,
         (-(h["CRPIX2"] - 1) - 0.5) * pix, (ny - h["CRPIX2"] + 0.5) * pix]
    im = ax.imshow(d, origin="lower", extent=e, cmap=cmap, vmin=vmin, vmax=vmax)
    ax.add_patch(plt.Circle((0, 0), 1, fill=False, color="w", lw=0.6, ls=":"))
    ax.set_xlim(-half, half); ax.set_ylim(-half, half)
    st = image_stats(fn, plane)
    ax.set_title(f"{title}\npeak {st['peak']:.0f} Jy/beam, {st['flux'] / 1e3:.1f} kJy", fontsize=9)
    ax.set_xticks([]); ax.set_yticks([])
    return im


# --------------------------------------------------------------------------- pipeline logs
def wsclean_commands(logfile):
    """All wsclean command lines of a P-AIRCARS log, in order."""
    out = []
    for line in open(logfile):
        m = re.search(r"INFO - (wsclean .*)$", line)
        if m:
            out.append(m.group(1).strip())
    return out


def selfcal_schedule(logfile):
    """Per self-cal round: threshold and calibration mode, as P-AIRCARS logged them."""
    out = []
    for line in open(logfile):
        m = re.search(r"Selfcal iteration : (\d+), Threshold: ([\d.]+), Calibration mode: (\w+)", line)
        if m:
            out.append(dict(round=int(m[1]), threshold=float(m[2]), calmode=m[3]))
    return out


def wsclean_arg(cmd, flag):
    """Value following a wsclean flag in a command string (None if absent)."""
    p = cmd.split()
    return p[p.index(flag) + 1] if flag in p else None


def latest(pattern):
    fs = sorted(glob.glob(pattern), key=os.path.getmtime)
    return fs[-1] if fs else None



def mac_direct_tools():
    """Mac (Colima container) only. P-AIRCARS starts hyperdrive and QuartiCal through udocker, and on the
    Mac neither works: hyperdrive cannot open the beam file ("HDF5 error: can't retrieve stat info"), and
    Python in the QuartiCal image crashes at start (core dump), so the Cen A model and the polarisation
    self-calibration fail (docs/paircars-mac.md). Here:
    - hyperdrive runs straight from the binary in P-AIRCARS's udocker image, with that image's own loader
      and libraries;
    - QuartiCal runs from a conda env `quartical` in the container, same version (0.2.6) as the image
      (walkthrough/mac/install_quartical.sh).
    P-AIRCARS is not changed: only the run_hyperdrive / run_quartical functions this Python session calls
    are replaced, in every loaded paircars module that holds them. Does nothing outside the container."""
    import subprocess
    import sys
    if not os.path.exists("/etc/paircars-mac-cap"):
        return False
    from paircars.utils import basic_utils
    import paircars.pipeline.import_model  # noqa: F401  (load the modules that bind the names)
    import paircars.utils.selfcal_utils  # noqa: F401
    env0 = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME")}
    repl = {}

    hits = glob.glob(f"{basic_utils.get_datadir()}/udocker/containers/*/ROOT/root/.cargo/bin/hyperdrive")
    if hits:
        root = hits[0].split("/root/.cargo/bin/")[0]
        libs = ":".join(f"{root}{d}" for d in ("/lib/x86_64-linux-gnu", "/usr/lib/x86_64-linux-gnu",
                                                 "/usr/lib/x86_64-linux-gnu/hdf5/serial"))

        def run_hyperdrive(hyperdrive_cmd, ncpu=1, verbose=False, **kw):
            args = hyperdrive_cmd.split()
            args = args[1:] if args and args[0] == "hyperdrive" else args
            r = subprocess.run([f"{root}/lib64/ld-linux-x86-64.so.2", "--library-path", libs, hits[0]] + args,
                               env=dict(env0, RAYON_NUM_THREADS=str(ncpu)), capture_output=not verbose, text=True)
            if r.returncode != 0 and not verbose:
                print((r.stderr or r.stdout)[-2000:])
            return r.returncode
        repl["run_hyperdrive"] = run_hyperdrive
        print("Mac: hyperdrive runs directly from", hits[0])
    else:
        print("Mac: no hyperdrive binary found in the udocker images")

    gq = os.path.expanduser("~/.conda/envs/quartical/bin/goquartical")
    if not os.path.exists(gq):
        gq = "/opt/miniforge3/envs/quartical/bin/goquartical"
    if os.path.exists(gq):
        def run_quartical(cmd, container_name="paircarsquartical", check_container=False, verbose=False, **kw):
            args = cmd.split()
            args = args[1:] if args and args[0] == "goquartical" else args
            r = subprocess.run([gq] + args, env=env0, capture_output=not verbose, text=True)
            if r.returncode != 0 and not verbose:
                print((r.stderr or r.stdout)[-2000:])
            return r.returncode
        repl["run_quartical"] = run_quartical
        print("Mac: QuartiCal runs from", gq)
    else:
        print("Mac: no quartical env; run walkthrough/mac/install_quartical.sh")

    for name, mod in list(sys.modules.items()):
        if name.startswith("paircars") and mod is not None:
            for k, f in repl.items():
                if hasattr(mod, k):
                    setattr(mod, k, f)
    return repl
