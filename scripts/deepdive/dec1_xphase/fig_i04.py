import json, glob, re, numpy as np
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
def load(path):
    out = {}
    for x in json.load(open(path))["results"]:
        if x["id"] == "I04" and x["where"].endswith("V to Q/U") and x["value"] is not None:
            m = re.match(r"ch \d+ ([\d.]+) MHz (\d+\.\d)", x["where"])
            out.setdefault(float(m.group(1)), []).append(abs(float(x["value"])))
    return out
now = {}
for f in glob.glob("qa/*/qa.json"):
    now.update(load(f))
bef = {}
for f in glob.glob("qa_p2/*/qa.json"):
    bef.update(load(f))
fig, ax = plt.subplots(figsize=(11, 5))
for d, col, lab, dx in ((bef, "red", "Before: second run (fitted Cen A phase)", -0.5), (now, "green", "Now: official runs", 0.5)):
    first = True
    for mhz, v in sorted(d.items()):
        ax.plot(np.full(len(v), mhz + dx), v, "o", color=col, ms=3.5, alpha=0.6, label=lab if first else None)
        first = False
ax.axhline(10, color="orange", ls="--", lw=1); ax.axhline(20, color="red", ls="--", lw=1)
ax.text(191, 11, "warning above 10°", color="orange", fontsize=8); ax.text(191, 21, "fail above 20°", color="red", fontsize=8)
ax.set_xlabel("Frequency (MHz)"); ax.set_ylabel("Angle of V into Q/U at the storm (°)")
ax.set_title("1 Dec 2015, test I04 (V into Q/U), 196–241 MHz, every 10 s frame", loc="left", fontsize=10)
ax.set_ylim(0, 60); ax.set_xlim(190, 246); ax.grid(alpha=.3); ax.legend(fontsize=9, loc="upper left")
n_fail_b = sum(sum(x > 20 for x in v) for v in bef.values()); n_fail_n = sum(sum(x > 20 for x in v) for v in now.values())
n_w_n = sum(sum(10 < x <= 20 for x in v) for v in now.values())
ax.text(0.99, 0.97, f"196–241 MHz before: {n_fail_b} frames fail\nNow: {n_fail_n} fail, {n_w_n} warn",
        transform=ax.transAxes, ha="right", va="top", fontsize=9, bbox=dict(fc="white", alpha=.8, lw=0))
fig.tight_layout(); fig.savefig("i04_dec1.png", dpi=120); fig.savefig("i04_dec1.svg")
print({k: (len(v), round(max(v), 1)) for k, v in sorted(now.items())})
