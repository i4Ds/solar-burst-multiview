import json,re,numpy as np
S=json.load(open("survey.json"))
def fkey(r,c):
    f=min(r["maps"],key=lambda x:abs(float(x)-int(c)*1.28),default=None)
    return f if f and abs(float(f)-int(c)*1.28)<.3 else None
def series(r,c,k):
    f=fkey(r,c); return np.array([q[k] if q and k in q else np.nan for q in r["maps"][f]]) if f else None
def T(r,c):
    D=r["channels"].get(c,{}).get("D"); return np.array(D["M"]) if D and "M" in D else None
def pairs(pat=r"(qs2|wt)_\d{10}"):
    for r in S:
        if not re.match(pat,r["tag"]): continue
        m=re.search(r"_ch(\d+)-(\d+)",r["tag"])
        if not m: continue
        a,b=m[1],m[2]; o=re.search(r"(\d{10})",r["tag"])[1]
        x,y=series(r,a,"quiet"),series(r,b,"quiet")
        q=np.nanmedian(y/x)*(float(a)/float(b))**2 if x is not None and y is not None and len(x) else np.nan
        va,vb=series(r,a,"srcV"),series(r,b,"srcV")
        yield dict(r=r,tag=r["tag"],obs=o,a=a,b=b,Ma=T(r,a),Mb=T(r,b),ratio=q,va=100*np.nanmedian(va) if va is not None and len(va) else np.nan,vb=100*np.nanmedian(vb) if vb is not None and len(vb) else np.nan,peak=np.nanmedian(series(r,a,"peak")/series(r,a,"level")) if va is not None and len(va) else np.nan)
if __name__=="__main__":
    for p in pairs():
        f=lambda M:"  --  none  --  " if M is None else f"{M[0,0]:5.2f} {100*M[0,3]:+4.0f} {100*(M[3,3]/M[0,0]-1):+4.0f}"
        A,B=p["Ma"],p["Mb"]
        pr=(B[0,0] if B is not None else 1)/(A[0,0] if A is not None else 1)
        print(f"{p['tag'][:30]:30s} {float(p['a'])*1.28:6.1f} | {f(A):16s}| {f(B):16s}| table ratio {pr:5.2f} map ratio {p['ratio']:5.2f} | V {p['va']:+4.0f} {p['vb']:+4.0f} pk/lev {p['peak']:.1f}")
    print("\nknown cases (walkthrough): in V/I no table -> predicted out")
    for tag,c,real,v in (("wt_1093148224_ch169-170","169",1/1.12,(-.25,-.20)),("wt_1093148224_ch169-170","170",1/1.23,(-.24,0)),("wt_1094959208_ch139-140","139",1/.49,None),("wt_1094959208_ch139-140","140",1/.31,None)):
        r=[r for r in S if r["tag"]==tag][0]; M=T(r,c); print(tag,c,"table alone",round(M[0,0],3),"measured",round(real,3)); print(M.round(2))
