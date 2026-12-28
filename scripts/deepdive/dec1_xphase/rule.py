import numpy as np

def _wrap(x):
    return (np.asarray(x, float) + 180) % 360 - 180

def _cmedian(ph):
    """Median of angles (deg) taken around their circular mean."""
    ph = np.asarray(ph, float); ph = ph[np.isfinite(ph)]
    if not len(ph):
        return np.nan
    c = np.degrees(np.angle(np.mean(np.exp(1j * np.radians(ph)))))
    return float(_wrap(c + np.median(_wrap(ph - c))))

def xp_outliers(rows, limit_deg=20.0, n_ref=4):
    """rows: (pair, ch, f_hz, phase_deg). A pair whose median phase is more than
    limit_deg from the day's median (over the pair medians) is an outlier. It gets
    one constant phase: the median of the fine channels of the n_ref nearest
    good pairs in frequency. Returns {pair: {...}}."""
    pairs = sorted({r[0] for r in rows}, key=lambda p: int(p.split("-")[0]))
    f = {p: np.median([r[2] for r in rows if r[0] == p]) for p in pairs}
    ph = {p: np.array([r[3] for r in rows if r[0] == p], float) for p in pairs}
    med = {p: _cmedian(ph[p]) for p in pairs}
    day = _cmedian([med[p] for p in pairs if np.isfinite(med[p])])
    bad = [p for p in pairs if np.isfinite(med[p]) and abs(_wrap(med[p] - day)) > limit_deg]
    good = [p for p in pairs if p not in bad and np.isfinite(med[p])]
    out = {}
    for p in bad:
        ref = sorted(good, key=lambda q: abs(f[q] - f[p]))[:n_ref]
        set_deg = _cmedian(np.concatenate([ph[q] for q in ref])) if ref else day
        out[p] = {"median_deg": round(med[p], 1), "day_median_deg": round(day, 1),
                  "set_deg": round(set_deg, 1), "from_pairs": sorted(ref, key=lambda q: int(q.split('-')[0]))}
    return out, med, day
