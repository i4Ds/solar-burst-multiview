import numpy as np,re
G=np.load("gains.npz")
S2C=np.array([[1,1,0,0],[0,0,1,1j],[0,0,1,-1j],[1,-1,0,0]]);C2S=np.linalg.inv(S2C)
def mueller(a,pos=None,lo=0,hi=1e9,how="mean",cap=None):
    """a: (nfreq,ant,4). pairs selected by length (m)"""
    out=[]
    for A in a:
        D=A.reshape(-1,2,2); ok=np.isfinite(A).all(-1)&(np.abs(np.linalg.det(np.nan_to_num(D)))>1e-3)
        J=np.zeros_like(D); J[ok]=np.linalg.inv(D[ok]); 
        if cap: ok&=(np.linalg.norm(J,axis=(1,2))<cap*np.median(np.linalg.norm(J[ok],axis=(1,2))))
        p,q=np.triu_indices(len(D),1); s=ok[p]&ok[q]
        if pos is not None: l=np.hypot(*(pos[p]-pos[q])[:,:2].T); s&=(l>lo)&(l<hi)
        p,q=p[s],q[s]
        if len(p)<20: continue
        K=np.einsum("pij,pkl->pikjl",J[p],J[q].conj()).reshape(-1,4,4)
        M=np.einsum("ij,pjk,kl->pil",C2S,K,S2C).real
        out.append(np.median(M,0) if how=="median" else M.mean(0))
    return np.mean(out,0) if out else None
if __name__=="__main__":
    print([k for k in G.files if k.startswith("pos")]); print(G["msname"][:5] if "msname" in G.files else "no ms")
    if "mspos" in G.files:
        a,b=G["mspos"],G["pos|1093148224"]; da=np.linalg.norm(a[:,None]-a[None],axis=-1); db=np.linalg.norm(b[:,None]-b[None],axis=-1); print("order check, max length difference m",np.abs(da-db).max())
    K=[("wt_1093148224_ch169-170|169",.90,.25,.20),("wt_1093148224_ch169-170|170",.816,.24,0),("wt_1094959208_ch139-140|139",2.05,None,None),("wt_1094959208_ch139-140|140",3.27,None,None)]
    for k,m,_,_ in K:
        a=G[k]; pos=G["pos|"+re.search(r"(1\d{9})",k)[1]]; n=np.sort(np.linalg.norm(np.nan_to_num(a),axis=-1).mean(0)); 
        print(k,"measured",m,"|",{nm:round(float(mueller(a,pos,**kw)[0,0]),2) for nm,kw in dict(all={},med=dict(how="median"),lt100=dict(hi=100),lt200=dict(hi=200),b20_150=dict(lo=20,hi=150),med150=dict(hi=150,how="median"),cap=dict(cap=2),cap150=dict(cap=2,hi=150)).items()}, "tile norm min/5%/50/95/max",np.round(n[[0,6,64,121,127]],2))
