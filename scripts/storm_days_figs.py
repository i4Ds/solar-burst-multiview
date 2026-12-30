"""Test values per 10 s frame against frequency, for the storm-day deep dive
(docs/deepdive-storm-days.md). Inputs: qa.json of the test runs (qs-cmp/stormqa/out2)
and the day's activity.json.
python scripts/storm_days_figs.py QADIR ACTIVITY.json OBSID LABEL OUT.svg TEST[:what] ..."""
import json, glob, re, sys, datetime, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams.update({"svg.fonttype": "none", "font.size": 9})
qadir, act, obsid, label, out, *tests = sys.argv[1:]
a = json.load(open(act))
storm = [c["frames_detail"][0]["mhz"] for c in a["channels"] if c["active"]]
burst = [c["frames_detail"][0]["mhz"] for c in a["channels"] if c["bursts_confirmed"]]
res = []
for f in glob.glob(f"{qadir}/qs2_{obsid}_*/qa.json"):
    res += json.load(open(f))["results"]
col = {"pass": "tab:green", "warn": "tab:orange", "fail": "tab:red", "error": "tab:red", "info": "tab:gray"}
fig, axs = plt.subplots(len(tests), 1, figsize=(9, 2.3 * len(tests) + .6), sharex=True, squeeze=False)
TITLES = {"I01": "I01 quiet-Sun T_B (MK, 95th percentile on the disk)", "I02": "I02 total flux (kJy)",
          "I03": "I03 dynamic range", "I04:I to V": "I04 median |V|/I on the disk",
          "I04:V to Q/U": "I04 angle of Q/U against V (deg)", "I04:disk": "quiet disk / off-disk noise (from I04)",
          "I07": "I07 offset of the disk centroid (R☉)", "I12": "I12 |V/I| at the brightest point",
          "I05": "I05 flux ratio of the pair", "I06": "I06 correlation of the pair"}
for ax, t in zip(axs[:, 0], tests):
    tid, _, what = t.partition(":")
    for m in storm: ax.axvspan(m - .9, m + .9, color="#d8e4f5", zorder=0)
    for m in burst: ax.axvline(m, color="tab:purple", lw=.8, ls=":", zorder=0)
    logy = False
    for r in res:
        if r["id"] != tid: continue
        if what == "disk":
            if r["status"] != "info": continue
            v, st = r["detail"].get("disk_over_noise"), "info"
        elif what and what not in r["where"]: continue
        else:
            v, st = r["value"], r["status"]
            if tid == "I12": v = abs(r["detail"].get("v_over_i", np.nan)) if r["status"] != "info" else None
        if not isinstance(v, (int, float)): continue
        mm = re.search(r"(\d+\.\d\d) MHz", r["where"])
        if mm: x = float(mm.group(1))
        else:  # pair results: mean of the pair's frequencies
            pr = re.search(r"pair (\d+)-(\d+)", r["where"])
            if not pr: continue
            x = (int(pr.group(1)) + int(pr.group(2))) / 2 * 1.28
        if tid in ("I02",):
            ax.set_yscale("symlog", linthresh=10)
        elif tid in ("I04", "I12", "I03", "I01", "I05") and v > 0:
            logy = True
        ax.scatter(x, v, s=9, c=col.get(st, "k"), alpha=.6, lw=0)
    if logy: ax.set_yscale("log")
    if what == "disk": ax.axhline(3, color="k", ls="--", lw=.8)
    if tid == "I12": ax.axhline(1.05, color="tab:red", ls="--", lw=.8)
    ax.set_title(TITLES.get(t, t), fontsize=9, loc="left")
for st in ("pass", "warn", "fail", "info"): axs[0, 0].scatter([], [], c=col[st], s=12, label=st if st != "info" else "not measurable")
axs[0, 0].fill_between([], [], color="#d8e4f5", label="noise-storm channel")
axs[0, 0].plot([], [], color="tab:purple", ls=":", label="burst channel")
axs[0, 0].legend(fontsize=7, ncol=6, loc="lower left", bbox_to_anchor=(0, 1.18))
axs[-1, 0].set_xlabel("Frequency (MHz)")
fig.suptitle(f"{label} ({obsid}): test values per 10 s frame, current tests (0a758a4)", fontsize=10, y=.995)
fig.text(.99, .003, "made " + datetime.date.today().isoformat(), ha="right", fontsize=7)
fig.tight_layout(); fig.savefig(out); fig.savefig(out.replace(".svg", ".png"), dpi=100)
print("ok", out)
