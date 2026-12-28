"""Façade sensitivity: loudest level within 20 m of each building. Run independent_recalculation.py first (writes ind.pkl).\nUsage: python facade_sensitivity.py DATA_DIR"""
import sys, numpy as np, pandas as pd, rasterio, math, warnings, pickle, geopandas as gpd
from scipy.spatial import cKDTree
warnings.filterwarnings("ignore"); D=sys.argv[1]
R,SL,SN=pickle.load(open("ind.pkl","rb")); p=R["pop"].values; T=p.sum()
F=dict(ROAD="Road_Noise_%s_England_Round_4_All",RAIL="Rail_Noise_%s_England_Round_4_All",AIR="Airport_Noise_Heathrow_%s")
res={}
bc=R.groupby("b")[["x","y"]].apply(lambda d:d.values)
for ind,S,th in(("Lden",SL,55),("Lnight",SN,50)):
    E={};L={}
    for s,f in F.items():
        with rasterio.open(f"{D}/raw/{f%ind}.tif") as r:a=r.read(1);t=r.transform
        ii,jj=np.nonzero(a>0); tr=cKDTree(np.c_[t.c+10*(jj+.5),t.f-10*(ii+.5)]); v=a[ii,jj]
        m={b:(v[[q for z in tr.query_ball_point(c,20.0001) for q in z]].max(initial=-1)) for b,c in bc.items()}
        L[s]=R.b.map(m).values; E[s]=(L[s]>=th)|(S[s]==1)
    n=np.stack(list(E.values())).sum(0); res[ind]=(n,L)
    print(ind,"facade rule: E",round(p[n>0].sum()),f"{p[n>0].sum()/T:.1%}","multi",f"{p[n>1].sum()/T:.1%}",{s:f"{p[E[s]].sum()/T:.1%}" for s in E})
g=lambda m: pd.Series(p*m).groupby(R.WD22NM).sum()
o=pd.read_csv(f"{D}/out/priority_scores_END.csv").set_index("ward"); n,L=res["Lden"]; e=n>0
w=pd.DataFrame({"T":g(1),"C2":g(e)}); ex=np.max([np.maximum(L[s]-55,0) for s in L],axis=0); w["C1"]=g(ex*e)/w.C2; w["C3"]=w.C2/w["T"]; w["C4"]=g(res["Lnight"][0]>0)/w["T"]; w["C6"]=g(n>1)/w.C2; w["C5"]=o.C5
def rank(w):
    q=w.copy(); 
    for c in("C1","C2","C5"): q[c]=np.minimum(1,w[c]/np.sort(w[c])[20])
    s=20*q.C1+25*q.C2+10*q.C3+15*q.C4+20*q.C5+10*q.C6; return s,s.rank(ascending=False).astype(int)
w["s"],w["r"]=rank(w); w["off"]=o["rank"]; w=w.sort_values("r"); print(w[["s","r","off"]].round(1).to_string()); print("max shift",(w.r-w.off).abs().max())
