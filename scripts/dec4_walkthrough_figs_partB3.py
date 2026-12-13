#!/usr/bin/env python3
"""Figures for section B3 of docs/paircars-walkthrough-dec4.md (flux scale from Cen A).

Makes, in figures/quiet2015/dec4_walkthrough/:
  B3_0_overview.svg        schematic of the B3 chain, with row/flag numbers read from the files below
  B3_1_split.svg           raw Cen A MS (time x channel) and what the split keeps
  B3_2_flag_cal.svg        per-tile flags after the calibrator flagging, the ANTENNA1-only rule, uv range
  B3_3_model.svg           hyperdrive model (MODEL_DATA) against the raw data
  B3_4_bandpass1.svg       round-1 bandpass, the flags at each stage, the residual rflag looks at
  B3_5_bandpass2_kcross.svg round-2 bandpass, cross-hand phase, check of the corrected data
  B3_6_join_att.svg        interpolation across the 12 channels and the attenuation factor

Read only, from P-AIRCARS-data/walkthrough/paircars (override with PAIRCARS_P):
  data/1133236576_ch76-77_rfiflag/1133236576_ch76-77.ms (+ .metafits)   raw Cen A, interference flagged
  data/1133236216_ch76-77/1133236216.metafits                          Sun attenuation
  work/1133236216_ch76-77_keep/20151204/*_target/calibrator_1133236576_ch_<c>_t_..._.ms
        split Cen A MS as the pipeline left them (DATA, MODEL_DATA, CORRECTED_DATA after round 2)
  work/.../calibrator_..._round_{1,2}.bcal, _round_2.kcrosscal           per-round tables
  out/1133236216_ch76-77_keep/20151204/calibrators/caltables/*.bcal, *.bcal.att14.0, *.kcrosscal
  out/.../calibrators/flag_summary/*_{basicflag,calflag_1,calflag_2}.summary   CASA flag summaries
  out/.../calibrators/ms_flags/*.flagversions/flags.finalflag_1                final flags
"""
import glob
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle
import numpy as np
from astropy.io import fits
from astropy.time import Time
from casacore.tables import table

from solarburst.config import REPO_ROOT

plt.rcParams["svg.fonttype"] = "none"
plt.rcParams["font.size"] = 10

P = os.environ.get("PAIRCARS_P", str(REPO_ROOT.parent / "P-AIRCARS-data/walkthrough/paircars"))
CAL_SRC = f"{P}/data/1133236576_ch76-77_rfiflag/1133236576_ch76-77.ms"
CAL_META = f"{P}/data/1133236576_ch76-77_rfiflag/1133236576.metafits"
SUN_META = f"{P}/data/1133236216_ch76-77/1133236216.metafits"
PIPE_W = glob.glob(f"{P}/work/1133236216_ch76-77_keep/20151204/*_target")[0]
PIPE_O = f"{P}/out/1133236216_ch76-77_keep/20151204/calibrators"
CALNAME = "calibrator_1133236576_ch_{c}_t_20151204035639_20151204035711"
FIG = REPO_ROOT / "figures/quiet2015/dec4_walkthrough"
PNG = os.environ.get("B3_PNG_DIR")          # optional PNG copies for inspection
CHANS = (76, 77)
CH = {76: "ch 76 (97.28 MHz)", 77: "ch 77 (98.56 MHz)"}
COL = {76: "tab:blue", 77: "tab:red"}
SPW = {76: range(1, 7), 77: range(9, 15)}   # fine channels kept by the split ("0:1~6", "0:9~14")
UVR = (36.3, 972.8)                          # model uv range in wavelengths (from channel 76)
C = 299.792458                               # m * MHz


def cal_ms(c):
    return f"{PIPE_W}/{CALNAME.format(c=c)}.ms"


def save(fig, name):
    fig.savefig(FIG / name, dpi=150)
    if PNG:
        fig.savefig(os.path.join(PNG, name.replace(".svg", ".png")), dpi=90)
    plt.close(fig)
    print(FIG / name)


def read_cal(path):
    t = table(path, ack=False)
    g = t.getcol("CPARAM").astype(complex)
    f = t.getcol("FLAG")
    ant = t.getcol("ANTENNA1")
    t.close()
    sw = table(path + "/SPECTRAL_WINDOW", ack=False)
    fr = sw.getcol("CHAN_FREQ")[0] / 1e6
    sw.close()
    return dict(g=g, f=f, ant=ant, freq=fr)


def read_ms(ms, cols=("DATA",)):
    t = table(ms, ack=False)
    out = {k: t.getcol(k) for k in ("ANTENNA1", "ANTENNA2", "TIME", "UVW", "FLAG") + tuple(cols)}
    t.close()
    sw = table(ms + "/SPECTRAL_WINDOW", ack=False)
    out["freq"] = sw.getcol("CHAN_FREQ")[0] / 1e6
    sw.close()
    out["uv"] = np.hypot(out["UVW"][:, 0], out["UVW"][:, 1])
    out["cross"] = out["ANTENNA1"] != out["ANTENNA2"]
    return out


def read_summary(path):
    ant, tot = {}, None
    for line in open(path):
        w = line.split()
        if w and w[0] == "antenna":
            ant[w[1]] = float(w[2])
        elif w and w[0] == "array":
            tot = float(w[2])
    return ant, tot


def summary(c, kind):
    return read_summary(f"{PIPE_O}/flag_summary/{CALNAME.format(c=c)}_{kind}.summary")


def final_flags(c):
    t = table(f"{PIPE_O}/ms_flags/{CALNAME.format(c=c)}.ms.flagversions/flags.finalflag_1", ack=False)
    f = t.getcol("FLAG")
    t.close()
    return f


def hhmmss(t):
    return Time(t / 86400, format="mjd").isot[11:19]


# ---------------------------------------------------------------- shared numbers
NAMES = np.array(table(cal_ms(76) + "/ANTENNA", ack=False).getcol("NAME"))
TD = fits.getdata(CAL_META, 1)
BAD = sorted(set(TD["TileName"][TD["Flag"] == 1]))
BADIDX = [int(np.where(NAMES == b)[0][0]) for b in BAD]
ATT_CAL, ATT_SUN = fits.getheader(CAL_META)["ATTEN_DB"], fits.getheader(SUN_META)["ATTEN_DB"]
ATT_FAC = 10 ** (-(ATT_SUN - ATT_CAL) / 20)

print("bad tiles (metafits):", BAD, "attenuation", ATT_CAL, ATT_SUN, "factor", ATT_FAC)


# ================================================================ B3.0 overview (schematic)
def fig_overview():
    raw = table(CAL_SRC, ack=False)
    nraw, traw = raw.nrows(), np.unique(raw.getcol("TIME"))
    raw.close()
    sp = table(cal_ms(76), ack=False)
    nsp, tsp = sp.nrows(), np.unique(sp.getcol("TIME"))
    sp.close()
    steps = [
        ("Cen A MS (input)", f"{len(traw)} steps of {np.median(np.diff(traw)):.0f} s, 16 channels\n{nraw:,} rows"),
        ("B3.1 split", f"one MS per coarse channel\n6 channels, {len(tsp)} steps of {np.median(np.diff(tsp)):.0f} s\n{nsp:,} rows each"),
        ("B3.2 flag", f"bad tiles, zeros,\ntfcrop, extend\nflagged: {summary(76, 'basicflag')[1]:.1f} % / {summary(77, 'basicflag')[1]:.1f} %"),
        ("B3.3 model", "hyperdrive: GLEAM-X sky\nthrough the tile beam\n-> MODEL_DATA (Jy)"),
        ("B3.4 bandpass, round 1", f"solve, apply,\nunflag all, rflag\nflagged: {summary(76, 'calflag_1')[1]:.1f} % / {summary(77, 'calflag_1')[1]:.1f} %"),
        ("B3.5 bandpass, round 2\n+ cross-hand phase", f"solve again, Kcross\nflagged: {summary(76, 'calflag_2')[1]:.1f} % / {summary(77, 'calflag_2')[1]:.1f} %"),
        ("B3.6 join + attenuation", f"interpolate across\n12 channels\ngains x 10^(-{ATT_SUN - ATT_CAL:.0f}/20) = {ATT_FAC:.3f}"),
        ("To the Sun (B4.2)", "bcal.att14.0 + kcrosscal\nper coarse channel"),
    ]
    fig, ax = plt.subplots(figsize=(13, 5.6))
    ax.set_xlim(0, 4); ax.set_ylim(-0.2, 2); ax.axis("off")
    for i, (h, txt) in enumerate(steps):
        r, k = divmod(i, 4)
        x0, y0 = k + 0.08, 1.12 - r * 1.0
        box = FancyBboxPatch((x0, y0), 0.8, 0.7, boxstyle="round,pad=0.02",
                             fc="#eef3fb" if 0 < i < len(steps) - 1 else "#f4f4f4", ec="0.3")
        ax.add_patch(box)
        ax.text(x0 + 0.4, y0 + 0.64, h, ha="center", va="top", fontsize=10, weight="bold")
        ax.text(x0 + 0.4, y0 + 0.38, txt, ha="center", va="top", fontsize=9.5)
        if k < 3 and i < len(steps) - 1:
            ax.annotate("", (x0 + 0.98, y0 + 0.35), (x0 + 0.84, y0 + 0.35), arrowprops=dict(arrowstyle="->", lw=1.4))
    ax.annotate("", (0.48, 0.84), (3.48, 1.10), arrowprops=dict(arrowstyle="->", lw=1.4, connectionstyle="arc3,rad=0.0"))
    ax.text(0.08, -0.15, "Schematic. Numbers from the files: flag fractions are CASA flag summaries of the pipeline run "
            "(ch 76 / ch 77);\nrow and step counts from the measurement sets.", fontsize=9, color="0.3")
    ax.set_title("B3: from the Cen A observation to the two tables applied to the Sun", fontsize=12)
    save(fig, "B3_0_overview.svg")


# ================================================================ B3.1 split
def fig_split():
    t = table(CAL_SRC, ack=False)
    a1, a2, tim = t.getcol("ANTENNA1"), t.getcol("ANTENNA2"), t.getcol("TIME")
    d, fl = t.getcol("DATA"), t.getcol("FLAG")
    t.close()
    sw = table(CAL_SRC + "/SPECTRAL_WINDOW", ack=False)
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
    tsp = {c: np.unique(table(cal_ms(c), ack=False).getcol("TIME")) for c in CHANS}
    keep_t = (ut >= tsp[76][0] - 6.1) & (ut <= tsp[76][-1] + 6.1)
    k0, k1 = np.where(keep_t)[0][[0, -1]]
    n_drop = k0

    fig = plt.figure(figsize=(13.5, 5.6))
    gs = fig.add_gridspec(2, 2, width_ratios=[2.3, 1], hspace=0.55, wspace=0.28)
    ax = fig.add_subplot(gs[:, 0])
    x = np.arange(len(ut) + 1) - 0.5
    y = np.arange(len(freq) + 1) - 0.5
    norm = matplotlib.colors.LogNorm(vmin=np.nanmin(amp), vmax=np.nanmax(amp))
    pm = ax.pcolormesh(x, y, amp, cmap="viridis", shading="flat", norm=norm)
    fig.colorbar(pm, ax=ax, pad=0.01, label="median |XX| over all baselines (uncalibrated units)")
    for j in range(len(freq)):
        for i in range(len(ut)):
            if flg[j, i] > 0.99:
                ax.add_patch(Rectangle((i - 0.5, j - 0.5), 1, 1, fc="none", ec="w", hatch="////", lw=0))
    # dropped time edges
    for lo, hi in ((-0.5, k0 - 0.5), (k1 + 0.5, len(ut) - 0.5)):
        ax.add_patch(Rectangle((lo, -0.5), hi - lo, len(freq), fc="white", alpha=0.55, ec="none"))
    ax.text((k0 - 1) / 2, 7.5, f"dropped:\nquack + 1 =\n{n_drop} steps\n({n_drop * dt:.0f} s)",
            ha="center", va="center", fontsize=9, color="k")
    ax.text((k1 + len(ut)) / 2, 7.5, f"dropped:\n{len(ut) - 1 - k1} steps\n({(len(ut) - 1 - k1) * dt:.0f} s)",
            ha="center", va="center", fontsize=9, color="k")
    # kept boxes per coarse channel and the averaging bins
    for c in CHANS:
        j0, j1 = SPW[c][0], SPW[c][-1]
        ax.add_patch(Rectangle((k0 - 0.5, j0 - 0.5), k1 - k0 + 1, j1 - j0 + 1, fc="none", ec=COL[c], lw=2.5))
        ax.text(k1 + 0.7, (j0 + j1) / 2, f"kept:\n{CH[c]}", color=COL[c], fontsize=9, va="center", weight="bold",
                bbox=dict(fc="white", ec="none", alpha=0.8))
        for b in range(1, 3):
            ax.plot([k0 - 0.5 + 3 * b] * 2, [j0 - 0.5, j1 + 0.5], color=COL[c], ls="--", lw=1.2)
    for j in (0, 7, 8, 15):
        ax.text((k0 + k1) / 2, j, "edge channel, dropped", fontsize=8.5, color="w", va="center", ha="center")
    ax.set_xticks(np.arange(0, len(ut), 3))
    ax.set_xticklabels([hhmmss(ut[i]) for i in range(0, len(ut), 3)], rotation=0, fontsize=9)
    ax.set_yticks(range(len(freq)))
    ax.set_yticklabels([f"{f:.2f}" for f in freq], fontsize=9)
    ax.set_xlabel(f"time (UT), one column per {dt:.0f} s step")
    ax.set_ylabel("fine channel centre (MHz)")
    ax.set_title("(a) Raw Cen A MS: 16 fine channels x 27 time steps; hatched = flagged in the input "
                 "(interference)\ncoloured boxes = what the split keeps; dashed = the three averaging bins", fontsize=10)

    for k, c in enumerate(CHANS):
        v = read_ms(cal_ms(c))
        ut2, inv2 = np.unique(v["TIME"], return_inverse=True)
        a = np.array([np.median(np.abs(v["DATA"][(inv2 == i) & v["cross"]][..., 0]), axis=0) for i in range(len(ut2))]).T
        axo = fig.add_subplot(gs[k, 1])
        axo.pcolormesh(np.arange(len(ut2) + 1) - 0.5, np.arange(len(v["freq"]) + 1) - 0.5, a, cmap="viridis",
                       norm=norm)
        axo.set_xticks(range(len(ut2)))
        axo.set_xticklabels([hhmmss(u) for u in ut2], fontsize=9)
        axo.set_yticks(range(len(v["freq"])))
        axo.set_yticklabels([f"{f:.2f}" for f in v["freq"]], fontsize=9)
        axo.set_ylabel("MHz")
        for sp in axo.spines.values():
            sp.set_edgecolor(COL[c]); sp.set_linewidth(2)
        axo.set_title(f"({'bc'[k]}) Split MS {CH[c]}: {len(v['freq'])} ch x {len(ut2)} steps of "
                      f"{np.median(np.diff(ut2)):.0f} s\n({len(v['TIME']):,} rows = 8256 baselines x {len(ut2)})", fontsize=9.5)
    axo.set_xlabel("time (UT), centre of each averaged step")
    fig.suptitle("B3.1  Cut out one coarse channel (Cen A, 1133236576)", fontsize=12, y=0.995)
    save(fig, "B3_1_split.svg")


# ================================================================ B3.2 flag the calibrator
def fig_flag():
    s76, tot76 = summary(76, "basicflag")
    s77, tot77 = summary(77, "basicflag")
    v = read_ms(cal_ms(76), cols=("DATA",))
    names = list(s76)
    pct = np.array([s76[n] for n in names])

    fig = plt.figure(figsize=(14, 8.2))
    gs = fig.add_gridspec(2, 3, height_ratios=[1, 1.05], hspace=0.5, wspace=0.32)
    ax = fig.add_subplot(gs[0, :])
    colors = ["tab:red" if n in BAD else ("tab:orange" if s76[n] >= 99.9 else "0.55") for n in names]
    ax.bar(range(len(names)), pct, color=colors, width=0.85)
    ax.axhline(100, color="k", lw=0.6, ls=":")
    ax.set_ylim(0, 115)
    for n in BAD:
        i = names.index(n)
        ax.text(i, pct[i] + 2, n.replace("Tile", ""), ha="center", fontsize=8.5, color="tab:red", rotation=90)
    i15 = names.index("Tile015")
    t15 = int(np.where(NAMES == "Tile015")[0][0])
    z15 = np.all(v["DATA"] == 0, axis=(1, 2))[(v["ANTENNA1"] == t15) | (v["ANTENNA2"] == t15)]
    ax.annotate(f"Tile015: {100 * z15.mean():.0f} % of its rows are exactly zero; fully flagged "
                "(not on the metafits bad list)", (i15, 100), (i15 + 4, 106),
                fontsize=9, color="tab:orange", arrowprops=dict(arrowstyle="->", color="tab:orange"))
    ax.annotate("a bad tile should be 100 % flagged;\nit is flagged only in rows where it is ANTENNA1",
                (names.index("Tile034"), pct[names.index("Tile034")]), (80, 76), fontsize=9, color="tab:red",
                arrowprops=dict(arrowstyle="->", color="tab:red"))
    ax.annotate("good tiles pick up 1/128 (0.78 %) for every bad tile\nthat comes before them in the antenna list",
                (110, pct[110]), (84, 45), fontsize=9, color="0.3", arrowprops=dict(arrowstyle="->", color="0.3"))
    ax.set_xticks(range(0, len(names), 8))
    ax.set_xticklabels([names[i].replace("Tile", "") for i in range(0, len(names), 8)], fontsize=9)
    ax.set_xlim(-1, len(names))
    ax.set_xlabel("tile (antenna index order of the MS)")
    ax.set_ylabel("flagged (%)")
    ax.set_title(f"(a) Flags per tile after B3.2, {CH[76]} (CASA flag summary of the pipeline run). "
                 f"Red: the {len(BAD)} tiles flagged in the metafits. Total flagged: {tot76:.2f} % "
                 f"(ch 77: {tot77:.2f} %)", fontsize=10)

    # (b) baseline matrix of the flag_badants rule (computed)
    a1, a2 = v["ANTENNA1"], v["ANTENNA2"]
    n = len(NAMES)
    axm = fig.add_subplot(gs[1, 0])
    axm.fill([0, n - 1, n - 1, 0], [0, 0, n - 1, 0], color="#dddddd")
    for b in BADIDX:
        axm.plot([b, n - 1], [b, b], color="tab:red", lw=1.6)
        axm.plot([b, b], [0, b], color="k", lw=0.8, ls=":")
    b = BADIDX[0]
    axm.annotate("row of Tile034\n(as ANTENNA1):\nflagged", (b + 60, b), (2, 70), fontsize=9, color="tab:red",
                 arrowprops=dict(arrowstyle="->", color="tab:red"))
    axm.annotate("column of Tile034\n(as ANTENNA2):\nnot flagged", (b, 10), (2, 112), fontsize=9, color="0.2",
                 arrowprops=dict(arrowstyle="->", color="0.2"))
    axm.set_xlim(-1, n); axm.set_ylim(n, -1); axm.set_aspect("equal")
    rule = np.isin(a1, BADIDX)
    axm.set_xlabel("ANTENNA2 index"); axm.set_ylabel("ANTENNA1 index")
    axm.set_title("(b) The bad-tile rule on all baselines (grey);\nred = flagged, dotted = left unflagged\n"
                  "(drawn from the code's rule, 11 bad tiles)", fontsize=9.5)

    # (c) uv distance in wavelengths
    axu = fig.add_subplot(gs[1, 1])
    lam = C / 97.275
    uvl = v["uv"][v["cross"]] / lam
    bins = np.logspace(0, 3.1, 60)
    axu.hist(uvl, bins=bins, color="0.6")
    axu.axvspan(bins[0], UVR[0], color="tab:red", alpha=0.15)
    axu.axvline(UVR[0], color="tab:red"); axu.axvline(UVR[1], color="tab:red")
    below = (v["uv"] / lam < UVR[0]).mean()
    axu.text(UVR[0] * 0.92, axu.get_ylim()[1] * 0.92, f"< {UVR[0]} λ (112 m)\n{100 * below:.1f} % of rows\n"
             "(autocorrelations\nincluded)", ha="right", va="top", fontsize=9, color="tab:red")
    axu.text(UVR[1] * 1.3, axu.get_ylim()[1] * 0.98, f"{UVR[1]} λ (3000 m)\nlongest baseline:\n{uvl.max():.0f} λ",
             ha="right", va="top", fontsize=9, color="tab:red", bbox=dict(fc="white", ec="none", alpha=0.85))
    axu.set_xscale("log")
    axu.set_xlabel("baseline length (wavelengths at 97.28 MHz)")
    axu.set_ylabel("number of rows")
    axu.set_title("(c) Baselines inside and outside the\nmodel's uv range (red lines)", fontsize=9.5)

    # (d) composition of the total (computed shares vs summary)
    d = v["DATA"]
    zero = np.all(d == 0, axis=(1, 2))
    auto = ~v["cross"]
    parts = {"bad tile as ANTENNA1": rule, f"all-zero data\n({zero.sum()} rows, all with Tile015)": zero & ~rule}
    axd = fig.add_subplot(gs[1, 2])
    bottom = 0
    cols = ["tab:red", "tab:orange"]
    for (lab, m), col in zip(parts.items(), cols):
        axd.bar(0, 100 * m.mean(), bottom=bottom, color=col, width=0.6, label=f"{lab}: {100 * m.mean():.2f} %")
        bottom += 100 * m.mean()
    rest = tot76 - bottom
    axd.bar(0, rest, bottom=bottom, color="0.75", width=0.6, label=f"remainder (tfcrop, extend;\nnot separated): {rest:.2f} %")
    bottom += rest
    axd.bar(1, tot76, color="0.4", width=0.6)
    axd.text(0, bottom + 0.15, f"{bottom:.2f} %", ha="center", fontsize=9)
    axd.text(1, tot76 + 0.15, f"{tot76:.2f} %", ha="center", fontsize=9)
    axd.set_xticks([0, 1]); axd.set_xticklabels(["computed from\nthe rules", "CASA summary\nafter B3.2"], fontsize=9)
    axd.set_ylabel(f"flagged, {CH[76]} (%)")
    axd.set_ylim(0, 13)
    axd.legend(fontsize=8.5, loc="upper left", frameon=False)
    axd.set_title("(d) Where the flags of ch 76 come from", fontsize=9.5)
    fig.suptitle("B3.2  Flag the calibrator", fontsize=12, y=0.995)
    save(fig, "B3_2_flag_cal.svg")
    return dict(tot76=tot76, tot77=tot77, below=below, rule=rule.mean(), zero=(zero & ~rule).mean(),
                auto=auto.mean(), rest=rest)


# ================================================================ B3.3 model
def fig_model():
    fig, axs = plt.subplots(1, 3, figsize=(14.5, 4.4), gridspec_kw=dict(width_ratios=[1.2, 1.2, 1]))
    out = {}
    for k, c in enumerate(CHANS):
        v = read_ms(cal_ms(c), cols=("DATA", "MODEL_DATA"))
        lam = C / v["freq"].mean()
        ch = 2
        ok = v["cross"] & ~v["FLAG"][:, ch, 0]
        x = v["uv"][ok] / lam
        ax = axs[k]
        ax.plot(x, np.abs(v["DATA"][ok, ch, 0]), ".", ms=1.5, color="0.6", rasterized=True,
                label="DATA (raw, uncalibrated units)")
        ax.plot(x, np.abs(v["MODEL_DATA"][ok, ch, 0]), ".", ms=1.5, color=COL[c], rasterized=True,
                label="MODEL_DATA (Jy, apparent)")
        ax.axvspan(x.min() * 0.9, UVR[0], color="k", alpha=0.08)
        ax.axvline(UVR[0], color="k", lw=0.8)
        ax.text(UVR[0] * 1.07, 3e4, f"{UVR[0]} λ (112 m): the model\nis used from here on", fontsize=9)
        ax.text(UVR[0] * 0.85, 3e3, "data above the model:\nlarge-scale Galactic\nemission (not tested here)", fontsize=9,
                ha="right")
        ax.set_xscale("log"); ax.set_yscale("log")
        ax.set_ylim(5, 1e5)
        ax.set_xlabel("baseline length (wavelengths)")
        ax.set_ylabel("|XX|")
        ax.legend(fontsize=9, loc="lower left", markerscale=6)
        ax.set_title(f"({'ab'[k]}) Cen A, {v['freq'][ch]:.2f} MHz ({CH[c][:5]}), XX, 3 x 12 s", fontsize=10)
        s = v["cross"] & (v["uv"] > 112) & (v["uv"] < 3000)
        ratio = np.median(np.abs(v["DATA"][s][:, 1:5, 0]) / np.abs(v["MODEL_DATA"][s][:, 1:5, 0]))
        out[c] = dict(ratio=ratio)
        for j, (lab, ls) in enumerate((("XX", "-"), ("XY", ":"), ("YX", "-."), ("YY", "--"))):
            mm = np.median(np.abs(v["MODEL_DATA"][s][..., j]), axis=0)
            axs[2].plot(v["freq"], mm, ls=ls, marker="o", ms=4, color=COL[c], label=lab if c == 76 else None)
            out[c][lab] = mm
    axs[2].set_xlabel("frequency (MHz)")
    axs[2].set_ylabel("median |MODEL_DATA| (Jy), 112-3000 m")
    axs[2].legend(fontsize=9, title="correlation", title_fontsize=9)
    axs[2].set_title("(c) The model in all four correlations\n(blue ch 76, red ch 77)", fontsize=10)
    fig.suptitle("B3.3  The sky model of Cen A: hyperdrive's GLEAM-X sky through the tile beam", fontsize=12)
    fig.tight_layout()
    save(fig, "B3_3_model.svg")
    return out


# ================================================================ B3.4 bandpass round 1
def input_flag_frac():
    """Flag fraction of the input Cen A MS in the kept channels and the kept time steps, per channel."""
    t = table(CAL_SRC, ack=False)
    tim, fl = t.getcol("TIME"), t.getcol("FLAG")
    t.close()
    tsp = np.unique(table(cal_ms(76), ack=False).getcol("TIME"))
    keep = (tim >= tsp[0] - 6.1) & (tim <= tsp[-1] + 6.1)
    return {c: fl[keep][:, list(SPW[c]), :].mean(axis=(0, 2)) for c in CHANS}


def fig_bandpass1():
    fin = input_flag_frac()
    fig = plt.figure(figsize=(14, 8))
    gs = fig.add_gridspec(2, 2, hspace=0.45, wspace=0.25)
    ax = fig.add_subplot(gs[0, 0])
    nflag = {}
    for c in CHANS:
        b = read_cal(f"{PIPE_W}/{CALNAME.format(c=c)}_round_1.bcal")
        g = np.where(b["f"], np.nan, np.abs(b["g"]))[..., 0]
        ax.plot(b["freq"], g.T, color=COL[c], lw=0.4, alpha=0.35, rasterized=True)
        ax.plot(b["freq"], np.nanmedian(g, axis=0), "o-", color="k", lw=1.5, ms=4,
                label="median over tiles" if c == 76 else None)
        nos = [f for j, f in enumerate(b["freq"]) if b["f"][:, j, 0].all()]
        for f in nos:
            ax.axvspan(f - 0.075, f + 0.075, color="0.85")
        nflag[c] = b["f"].all(axis=(1, 2)).sum()
    ax.text(98.5, 1.2, "grey: no solution", ha="center", fontsize=9)
    ax.set_ylim(0.1, 1.3)
    ax.set_xlabel("frequency (MHz)")
    ax.set_ylabel("|gain| X feed")
    ax.legend(fontsize=9, loc="upper left")
    ax.set_title("(a) Round-1 bandpass: one thin line per tile (blue ch 76, red ch 77).\n"
                 "Grey bands: channels flagged in the input, so nothing to solve", fontsize=10)

    # (b) total flags per stage
    axb = fig.add_subplot(gs[0, 1])
    stages = ["input\n(kept part)", "after B3.2\nflagging", "after round-1\nunflag + rflag", "after round 2\n(final)"]
    vals = {c: [100 * fin[c].mean(), summary(c, "basicflag")[1], summary(c, "calflag_1")[1],
                summary(c, "calflag_2")[1]] for c in CHANS}
    w = 0.38
    for k, c in enumerate(CHANS):
        xs = np.arange(4) + (k - 0.5) * w
        axb.bar(xs, vals[c], w, color=COL[c], label=CH[c])
        for xx, vv in zip(xs, vals[c]):
            axb.text(xx, vv + 1, f"{vv:.1f}", ha="center", fontsize=8.5)
    axb.set_xticks(range(4)); axb.set_xticklabels(stages, fontsize=9)
    axb.set_ylabel("flagged (%)")
    axb.set_ylim(0, 62)
    axb.legend(fontsize=9)
    axb.set_title("(b) Fraction flagged at each stage (CASA flag summaries)", fontsize=10)

    # (c) per channel: input vs final
    axc = fig.add_subplot(gs[1, 0])
    for c in CHANS:
        fr = read_ms(cal_ms(c), cols=())["freq"]
        ff = final_flags(c).mean(axis=(0, 2))
        axc.bar(fr - 0.035, 100 * fin[c], 0.065, color="0.7", label="input (flagged by hand)" if c == 76 else None)
        axc.bar(fr + 0.035, 100 * ff, 0.065, color=COL[c], label=f"final, {CH[c]}")
        for f_, a_, b_ in zip(fr, fin[c], ff):
            if a_ > 0.5 and b_ > 0.5:
                axc.text(f_, 102, f"{100 * a_:.0f} -> {100 * b_:.0f} %", ha="center" if f_ < 98.5 else "left",
                         fontsize=8.5)
            elif a_ > 0.5:
                axc.annotate(f"{f_:.2f} MHz: {100 * a_:.0f} % flagged in the input,\n{100 * b_:.0f} % at the end",
                             (f_ + 0.035, 100 * b_ + 1), (96.85, 70), fontsize=9, weight="bold",
                             arrowprops=dict(arrowstyle="->"))
    axc.set_ylim(0, 115)
    axc.set_xlabel("frequency (MHz)")
    axc.set_ylabel("flagged (%)")
    axc.legend(fontsize=9, loc="upper left")
    axc.set_title("(c) Flags per channel: input against what the pipeline ends with", fontsize=10)

    # (d) the residual rflag looks at (from round-2 corrected data)
    axd = fig.add_subplot(gs[1, 1])
    res = {}
    for c in CHANS:
        v = read_ms(cal_ms(c), cols=("CORRECTED_DATA", "MODEL_DATA"))
        s = v["cross"] & (v["uv"] > 112) & (v["uv"] < 3000)
        r = np.abs(v["CORRECTED_DATA"] - v["MODEL_DATA"])[..., 0] / np.abs(v["MODEL_DATA"])[..., 0]
        r[v["FLAG"][..., 0]] = np.nan
        rr = np.nanmedian(r[s], axis=0)
        res[c] = rr
        axd.plot(v["freq"], rr, "o-", color=COL[c], label=CH[c])
    i = 4
    axd.annotate(f"98.80 MHz: residual {res[77][i]:.2f} x model\n(interference left in, only "
                 f"{100 * final_flags(77).mean(axis=(0, 2))[i]:.0f} % flagged)",
                 (read_ms(cal_ms(77), cols=())["freq"][i], res[77][i]), (97.0, 1.5), fontsize=9,
                 arrowprops=dict(arrowstyle="->"))
    axd.set_ylim(0, 2.1)
    axd.set_xlabel("frequency (MHz)")
    axd.set_ylabel("median |CORRECTED - MODEL| / |MODEL|, XX")
    axd.legend(fontsize=9, loc="center left")
    axd.set_title("(d) Residual after calibration (round-2 data, 112-3000 m, unflagged)", fontsize=10)
    fig.suptitle("B3.4  Bandpass, first round, and the flag reset", fontsize=12, y=0.995)
    save(fig, "B3_4_bandpass1.svg")
    return dict(fin=fin, vals=vals, res=res, nflag=nflag)


# ================================================================ B3.5 bandpass round 2 + Kcross
def unwrap_deg(ph):
    """Unwrap phases (deg) along the last axis over finite values only; first finite value in -180..180."""
    out = np.full_like(ph, np.nan)
    for i, row in enumerate(ph):
        ok = np.isfinite(row)
        if ok.sum():
            out[i, ok] = np.unwrap(row[ok], period=360)
    return out


def fig_bandpass2():
    fig = plt.figure(figsize=(14.5, 8.2))
    gs = fig.add_gridspec(2, 3, hspace=0.5, wspace=0.3)
    axa, axb = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1])
    axk, axd, axe = fig.add_subplot(gs[0, 2]), fig.add_subplot(gs[1, :2]), fig.add_subplot(gs[1, 2])
    out = {}
    for c in CHANS:
        b = read_cal(f"{PIPE_W}/{CALNAME.format(c=c)}_round_2.bcal")
        g = np.where(b["f"], np.nan, b["g"])
        for p, ls in ((0, "-"), (1, "--")):
            axa.plot(b["freq"], np.abs(g[..., p]).T, ls=ls, color=COL[c], lw=0.4, alpha=0.3, rasterized=True)
            axa.plot(b["freq"], np.nanmedian(np.abs(g[..., p]), axis=0), ls=ls, marker="o", ms=4, color="k",
                     label=("median X" if p == 0 else "median Y") if c == 76 else None)
        axb.plot(b["freq"], unwrap_deg(np.degrees(np.angle(g[..., 0]))).T, color=COL[c], lw=0.4, alpha=0.35,
                 rasterized=True)
        k = read_cal(f"{PIPE_W}/{CALNAME.format(c=c)}_round_2.kcrosscal")
        ph = np.degrees(np.angle(k["g"][0, :, 0]))
        axk.plot(k["freq"], ph, "o-", color=COL[c], label=CH[c])
        out[c] = dict(kcross=ph, freq=k["freq"])

        # cross-hand phase check on the data: XY, YX against the model, with the bandpass only, then with Kcross
        v = read_ms(cal_ms(c), cols=("DATA", "MODEL_DATA", "CORRECTED_DATA"))
        lam = C / 97.275
        s = v["cross"] & (v["uv"] / lam >= UVR[0]) & (v["uv"] / lam <= UVR[1])
        a1, a2 = v["ANTENNA1"][s], v["ANTENNA2"][s]
        gb = b["g"]          # unflagged values used as stored
        gx1, gy1, gx2, gy2 = gb[a1, :, 0], gb[a1, :, 1], gb[a2, :, 0], gb[a2, :, 1]
        D, M, Cd = v["DATA"][s], v["MODEL_DATA"][s], v["CORRECTED_DATA"][s]
        fl = v["FLAG"][s]
        bxy = D[..., 1] / (gx1 * np.conj(gy2))
        byx = D[..., 2] / (gy1 * np.conj(gx2))
        before = bxy * np.conj(M[..., 1]) + M[..., 2] * np.conj(byx)
        after = Cd[..., 1] * np.conj(M[..., 1]) + M[..., 2] * np.conj(Cd[..., 2])
        for arr in (before, after):
            arr[fl[..., 1] | fl[..., 2]] = 0
        pb = np.degrees(np.angle(before.sum(0)))
        pa = np.degrees(np.angle(after.sum(0)))
        nok = (~(fl[..., 1] | fl[..., 2])).sum(0)
        pb[nok == 0] = np.nan; pa[nok == 0] = np.nan
        axd.plot(v["freq"], pb, "o-", color=COL[c], label=f"{CH[c][:5]}: bandpass only")
        axd.plot(v["freq"], pa, "s--", color=COL[c], mfc="white",
                 label=f"{CH[c][:5]}: bandpass + Kcross")
        out[c].update(before=pb, after=pa)
        I = lambda x: 0.5 * (x[..., 0] + x[..., 3])
        q = np.abs(I(Cd)) / np.abs(I(M))
        q[fl[..., 0] | fl[..., 3]] = np.nan
        qq = np.nanmedian(q, axis=0)
        axe.plot(v["freq"], qq, "o-", color=COL[c], label=CH[c])
        out[c]["ratio"] = qq
    axa.set_ylim(0.2, 1.6)
    axa.set_ylabel("|gain|"); axa.set_xlabel("frequency (MHz)")
    axa.legend(fontsize=9, loc="lower left")
    axa.set_title("(a) Round-2 bandpass amplitude, one line\nper tile; solid X, dashed Y", fontsize=10)
    axb.set_ylabel("gain phase X (deg)"); axb.set_xlabel("frequency (MHz)")
    axb.set_title("(b) Round-2 bandpass phase, X feed, one line\nper tile (relative to the reference tile)", fontsize=10)
    axk.axhline(0, color="k", lw=0.5)
    axk.set_ylabel("cross-hand phase (deg)"); axk.set_xlabel("frequency (MHz)")
    f77 = out[77]["freq"]
    kk = out[77]["kcross"]
    axk.annotate("0°: channel fully flagged,\nno measurement", (f77[0], kk[0]), (96.9, 22), fontsize=9,
                 arrowprops=dict(arrowstyle="->", lw=0.8))
    axk.annotate(f"{kk[4]:.0f}°", (f77[4], kk[4]), (98.2, -24), fontsize=9, arrowprops=dict(arrowstyle="->", lw=0.8))
    axk.annotate(f"{kk[5]:.0f}°, from the\n{100 * (1 - final_flags(77).mean(axis=(0, 2))[5]):.1f} % of data\nleft unflagged",
                 (f77[5], kk[5]), (98.15, 55), fontsize=9, arrowprops=dict(arrowstyle="->", lw=0.8))
    axk.legend(fontsize=9, loc="upper left")
    axk.set_title("(c) Kcross: one phase per channel,\nthe same for all 128 tiles", fontsize=10)
    axd.axhline(0, color="k", lw=0.5)
    axd.set_ylim(-40, 140)
    axd.set_xlabel("frequency (MHz)")
    axd.set_ylabel("phase of XY, YX against the model (deg)")
    axd.legend(fontsize=9, ncol=2, loc="upper left")
    axd.set_title("(d) What Kcross removes: phase between the X and Y signal paths, summed over all baselines "
                  "36-973 λ\n(bandpass only: DATA divided by the round-2 gains here; with Kcross: the pipeline's "
                  "CORRECTED_DATA)", fontsize=10)
    axe.axhline(1, color="k", lw=0.5)
    axe.set_ylim(0.9, 1.45)
    axe.set_xlabel("frequency (MHz)")
    axe.set_ylabel("median |I corrected| / |I model|")
    axe.legend(fontsize=9, loc="upper left")
    axe.set_title("(e) Stokes I after calibration,\nper baseline, 112-3000 m", fontsize=10)
    fig.suptitle("B3.5  Bandpass, second round, and the cross-hand phase", fontsize=12, y=0.995)
    save(fig, "B3_5_bandpass2_kcross.svg")
    return out


# ================================================================ B3.6 join + attenuation
def fig_join():
    r2 = {c: read_cal(f"{PIPE_W}/{CALNAME.format(c=c)}_round_2.bcal") for c in CHANS}
    fi = {c: read_cal(f"{PIPE_O}/caltables/calibrator_1133236576_ch_{c}.bcal") for c in CHANS}
    at = {c: read_cal(f"{PIPE_O}/caltables/calibrator_1133236576_ch_{c}.bcal.att14.0") for c in CHANS}
    freq = np.r_[r2[76]["freq"], r2[77]["freq"]]
    g2 = np.concatenate([r2[c]["g"] for c in CHANS], axis=1)
    f2 = np.concatenate([r2[c]["f"] for c in CHANS], axis=1)
    gi = np.concatenate([fi[c]["g"] for c in CHANS], axis=1)
    ga = np.concatenate([at[c]["g"] for c in CHANS], axis=1)
    full = f2.all(axis=(1, 2))

    fig = plt.figure(figsize=(14.5, 7.8))
    gs = fig.add_gridspec(2, 3, hspace=0.5, wspace=0.32)
    ax = fig.add_subplot(gs[0, :2])
    part = np.where((f2[..., 0].any(1)) & ~f2[..., 0].all(1))[0]
    show = [t for t in range(len(NAMES)) if not full[t]][:0] + list(part[:3]) + [0, 60]
    show = list(dict.fromkeys(show))[:5]
    cm = plt.get_cmap("tab10")
    for k, t in enumerate(show):
        col = cm(k + 2)
        ax.plot(freq, np.abs(gi[t, :, 0]), "-", color=col, lw=1.2)
        ok = ~f2[t, :, 0]
        ax.plot(freq[ok], np.abs(g2[t, ok, 0]), "o", color=col, ms=6, label=f"{NAMES[t]}")
        ax.plot(freq[~ok], np.abs(gi[t, ~ok, 0]), "o", mfc="white", mec=col, ms=7, mew=1.5)
    ax.axvline((freq[5] + freq[6]) / 2, color="k", lw=0.6, ls=":")
    ax.text((freq[5] + freq[6]) / 2, 0.25, "ch 76 | ch 77", ha="center", va="bottom", fontsize=9,
            bbox=dict(fc="white", ec="none"))
    ax.plot([], [], "o", color="0.4", label="solved (round 2)")
    ax.plot([], [], "o", mfc="white", mec="0.4", label="flagged -> filled by a straight line")
    ax.set_xlabel("frequency (MHz)")
    ax.set_ylabel("|gain| X feed")
    ax.legend(fontsize=8.5, ncol=2, loc="upper left")
    ax.set_title("(a) Some tiles with filled-in entries, across the 12 channels. 98.16 MHz: filled between "
                 "neighbours;\n98.96 MHz, the last channel: filled by extending the line from the two "
                 "channels below it", fontsize=10)

    axn = fig.add_subplot(gs[0, 2])
    nf = f2.any(axis=2).sum(axis=0)
    axn.bar(freq, nf, 0.12, color=["tab:blue"] * 6 + ["tab:red"] * 6)
    for f_, n_ in zip(freq, nf):
        axn.text(f_, n_ + 2, str(n_), ha="center", fontsize=8.5)
    axn.set_ylim(0, 145)
    axn.set_xlabel("frequency (MHz)")
    axn.set_ylabel("tiles with a flagged gain (of 128)")
    tile1 = np.where(full)[0]
    axn.set_title(f"(b) Entries filled per channel\n(fully flagged tile {', '.join(NAMES[tile1])}: "
                  f"gain set to {np.abs(gi[tile1[0], 0, 0]):.0f})" if len(tile1) else "(b) Entries filled",
                  fontsize=10)

    axr = fig.add_subplot(gs[1, 0])
    ratio3 = np.abs(ga) / np.abs(gi)
    ratio = ratio3.ravel()
    for p in range(2):
        axr.plot(np.repeat(freq[None], ratio3.shape[0], 0).ravel(), ratio3[..., p].ravel(), ".", ms=3,
                 color="0.4", rasterized=True)
    axr.axhline(ATT_FAC, color="tab:red", lw=0.8, label=f"10^(-{ATT_SUN - ATT_CAL:.0f}/20) = {ATT_FAC:.4f}")
    axr.set_ylim(0, 0.3)
    axr.legend(fontsize=9, loc="lower center")
    axr.set_xlabel("frequency (MHz)")
    axr.set_ylabel("|gain after| / |gain before|")
    axr.set_title(f"(c) The scaling, all {ratio.size} entries of both tables\n"
                  f"(128 tiles x 12 channels x 2 feeds): {ratio.min():.5f} to {ratio.max():.5f}", fontsize=10)

    axm = fig.add_subplot(gs[1, 1])
    axm.plot(freq, np.nanmedian(np.abs(gi[~full]), axis=(0, 2)), "o-", color="k", label="joined, interpolated (.bcal)")
    axm.plot(freq, np.nanmedian(np.abs(ga[~full]), axis=(0, 2)), "s-", color="tab:green", label=".bcal.att14.0")
    axm.set_ylim(0, 0.95)
    axm.set_xlabel("frequency (MHz)")
    axm.set_ylabel("median |gain| over tiles")
    axm.legend(fontsize=9, loc="center left")
    axm.set_title("(d) Median gain before and after\nthe attenuation factor", fontsize=10)

    axs = fig.add_subplot(gs[1, 2]); axs.axis("off")
    axs.set_xlim(0, 1); axs.set_ylim(0, 1)
    axs.text(0.0, 0.95, "(e) What it does to the Sun (schematic, arithmetic only)", fontsize=10, va="top")
    lines = [f"Cen A observed with {ATT_CAL:.0f} dB attenuation, Sun with {ATT_SUN:.0f} dB.",
             f"Gains x {ATT_FAC:.3f}.",
             "Applying a table divides a visibility by the gains",
             "of its two tiles:",
             f"   V / (g_i g_j*)  ->  V / ({ATT_FAC:.3f}² g_i g_j*)",
             f"   = V x {1 / ATT_FAC ** 2:.2f}",
             f"{1 / ATT_FAC ** 2:.2f} = 10^({ATT_SUN - ATT_CAL:.0f}/10): exactly the {ATT_SUN - ATT_CAL:.0f} dB of",
             "extra attenuation on the Sun."]
    for i, l in enumerate(lines):
        axs.text(0.02, 0.8 - i * 0.1, l, fontsize=9.5, va="top", family="DejaVu Sans")
    fig.suptitle("B3.6  Join the two coarse channels and correct for the attenuation", fontsize=12, y=0.995)
    save(fig, "B3_6_join_att.svg")
    filled_last = f2[:, -1, :].any(axis=1).sum()
    return dict(nf=nf, full=NAMES[full].tolist(), ratio=(ratio.min(), ratio.max()), filled_last=filled_last,
                med_before=np.nanmedian(np.abs(gi[~full]), axis=(0, 2)), med_after=np.nanmedian(np.abs(ga[~full]), axis=(0, 2)))


if __name__ == "__main__":
    FIG.mkdir(parents=True, exist_ok=True)
    fig_overview()
    fig_split()
    print("B3.2:", fig_flag())
    m = fig_model()
    print("B3.3 data/model ratio:", {c: round(float(m[c]["ratio"]), 3) for c in CHANS},
          {c: {k: np.round(m[c][k], 1).tolist() for k in ("XX", "XY", "YX", "YY")} for c in CHANS})
    r = fig_bandpass1()
    print("B3.4:", {c: np.round(100 * r["fin"][c], 1).tolist() for c in CHANS}, r["vals"],
          {c: np.round(r["res"][c], 2).tolist() for c in CHANS}, "fully flagged tiles r1:", r["nflag"])
    k = fig_bandpass2()
    print("B3.5:", {c: {kk: np.round(k[c][kk], 2).tolist() for kk in ("kcross", "before", "after", "ratio")} for c in CHANS})
    print("B3.6:", fig_join())
