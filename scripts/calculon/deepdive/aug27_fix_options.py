import json, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.rcParams["svg.fonttype"]="none"
r=json.load(open("results.json")); q=lambda k:np.array(r[k]["quiet"])/1e3; tot=lambda k:np.array(r[k]["total"])/1e3
# one factor per channel for the whole scan: restores the whole-Sun flux to its value before the leakage correction
f={c:np.median(tot(f"{c}_noD"))/np.median(tot(f"{c}_D{c}")) for c in (169,170)}
print("factors",f)
C=[("now: each channel with its own table",q("169_D169"),q("170_D170"),"tab:red"),
   ("one table for both channels (216.31 MHz)",q("169_D169"),q("170_D169"),"tab:blue"),
   ("no leakage correction on the brightness",q("169_noD"),q("170_noD"),"tab:green"),
   ("own table, brightness scale restored (calculated)",q("169_D169")*f[169],q("170_D170")*f[170],"tab:orange")]
t=np.arange(28)*10+5
fig,ax=plt.subplots(1,3,figsize=(16,5.6),sharex=True)
for n,a,b,c in C:
    ls="--" if "calculated" in n else "-"
    ax[0].plot(t,a,ls,marker="o",ms=3,color=c); ax[1].plot(t,b,ls,marker="o",ms=3,color=c); ax[2].plot(t,b/a,ls,marker="o",ms=3,color=c,label=n)
    print(f"{n:52s} {np.median(a):.1f} {np.median(b):.1f} ratio {np.median(b/a):.3f}")
for i,s in enumerate(("216.31 MHz","217.60 MHz")): ax[i].set_title(f"Quiet-disk flux, {s}"); ax[i].set_ylabel("kJy"); ax[i].set_ylim(25,50)
ax[2].axhspan(.95,1.07,color="0.9",zorder=0); ax[2].set_title("Ratio 217.60 / 216.31 MHz\n(grey: quiet-Sun range 0.95-1.07)")
for x in ax: x.axvline(185,color="0.6",lw=.8,ls=":"); x.set_xlabel("seconds after 04:16:54 UT (dotted: burst 04:19:55)")
h,l=ax[2].get_legend_handles_labels(); fig.legend(h,l,loc="lower center",ncol=2,fontsize=10)
fig.suptitle("27 Aug 2014 (1093148224): what each fix would do to the brightness, 28 maps of 10 s")
fig.tight_layout(rect=(0,.11,1,1)); fig.savefig("fix_options.png",dpi=120); fig.savefig("fix_options.svg")
