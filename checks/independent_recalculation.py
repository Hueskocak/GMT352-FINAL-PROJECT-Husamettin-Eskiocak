"""Independent recomputation: point-in-polygon joins and KD-trees instead of the pipeline's rasterize/ndimage calls."""
import sys, math, numpy as np, pandas as pd, geopandas as gpd, rasterio, warnings
from scipy.spatial import cKDTree
warnings.filterwarnings("ignore")
D=sys.argv[1]
F={("ROAD","Lden"):"Road_Noise_Lden_England_Round_4_All",("ROAD","Lnight"):"Road_Noise_Lnight_England_Round_4_All",("RAIL","Lden"):"Rail_Noise_Lden_England_Round_4_All",("RAIL","Lnight"):"Rail_Noise_Lnight_England_Round_4_All",("AIR","Lden"):"Airport_Noise_Heathrow_Lden",("AIR","Lnight"):"Airport_Noise_Heathrow_Lnight"}
W=gpd.read_file(f"{D}/ons/hounslow_wards_2022_bfc.geojson").to_crs(27700)[["WD22CD","WD22NM","geometry"]]
O=gpd.read_file(f"{D}/ons/hounslow_oa21.geojson").to_crs(27700)[["OA21CD","geometry"]].merge(pd.read_csv(f"{D}/ons/census2021_ts001_hounslow_oa.csv"),on="OA21CD")
print("OAs",len(O),"census sum",O.POP2021.sum(),"wards",len(W))
B=gpd.read_file(f"{D}/osm/hounslow_buildings.gpkg").to_crs(27700)[["geometry"]]; B["b"]=np.arange(len(B))
I=gpd.read_file(f"{D}/osm/hounslow_important_buildings.gpkg").to_crs(27700); N=I[~I.CLASSIFICA.isin(["Medical Care Accommodation","Hospice"])][["geometry"]]
x0,y0,x1,y1=W.total_bounds
xs=np.arange(math.floor((x0)/10)*10,x1+10,10); ys=np.arange(math.floor(y0/10)*10,y1+10,10)
with rasterio.open(f"{D}/raw/{F['ROAD','Lden']}.tif") as r: t=r.transform; print("lattice",t.c%10,t.f%10)
ox=(t.c%10+5)%10; oy=(t.f%10+5)%10
xs=xs+ox; ys=ys+oy
X,Y=np.meshgrid(xs,ys); P=gpd.GeoDataFrame(geometry=gpd.points_from_xy(X.ravel(),Y.ravel()),crs=27700)
P=P.sjoin(W,predicate="within").drop(columns="index_right"); P=P[~P.index.duplicated()]
P=P.sjoin(O[["OA21CD","POP2021","geometry"]],predicate="within",how="left").drop(columns="index_right"); P=P[~P.index.duplicated()]
P=P.sjoin(B,predicate="within",how="left").drop(columns="index_right"); P=P[~P.index.duplicated(keep="last")]
nr=P[["geometry"]].sjoin(N,predicate="within").index.unique()
P["res"]=P.b.notna()&~P.index.isin(nr); P["x"]=P.geometry.x; P["y"]=P.geometry.y
print("cells in wards",len(P)); cnt=P[P.res].groupby("OA21CD").size(); print("OAs without residential cell:",len(set(O.OA21CD)-set(cnt.index)))
R=P[P.res&P.OA21CD.notna()].copy(); R["pop"]=R.POP2021/R.OA21CD.map(cnt); print("allocated",R["pop"].sum(), "res cells",len(R))
R=R.reset_index(drop=True); T=R["pop"].sum()
allb=gpd.GeoDataFrame(geometry=[])
lev={}
for k,f in F.items():
    with rasterio.open(f"{D}/raw/{f}.tif") as r: a=r.read(1).astype(float); t=r.transform
    j=((R.x-t.c)/10).astype(int).values; i=((t.f-R.y)/10).astype(int).values
    ins=(i>=0)&(i<a.shape[0])&(j>=0)&(j<a.shape[1]); v=np.full(len(R),np.nan); v[ins]=a[i[ins],j[ins]]
    if k[0]=="AIR":
        l=np.where(v>0,v,np.where(ins,-1,np.nan)); lev[k]=(l,np.zeros(len(R),bool)); print(k,"valid share pop",round(R["pop"][v>0].sum()/T,3),"min valid",a[a>0].min()); continue
    ii,jj=np.nonzero(a>0); C=np.c_[t.c+10*(jj+.5),t.f-10*(ii+.5)]; tr=cKDTree(C); va=a[ii,jj]
    z=np.nonzero(v==0)[0]; l=v.copy(); l[~ins]=np.nan
    dist,q=tr.query(R[["x","y"]].values[z]); near=va[q]
    edge=np.minimum.reduce([i[z],j[z],a.shape[0]-1-i[z],a.shape[1]-1-j[z]])*10
    # building ring: all valid cells within 20 m of any cell centre of the building
    ring={}
    need=set(R.b.values[z].astype(int)); cells=P[P.b.isin(need)].groupby("b")[["x","y"]].apply(lambda d:d.values)
    for b,c in cells.items():
        idx=[m for s in tr.query_ball_point(c,20.0001) for m in s]
        if idx: ring[b]=va[idx].max()
    est=np.array([ring.get(int(b),n) for b,n in zip(R.b.values[z],near)]); est[edge<dist]=np.nan
    l[z]=est; e=np.zeros(len(R),bool); e[z]=True; lev[k]=(l,e)
    print(k,"zero-coded share of residents",round(R["pop"].values[z].sum()/T,4),"outside extent",round(R["pop"].values[~ins].sum(),1))
TH={"END":{"Lden":dict(ROAD=55,RAIL=55,AIR=55),"Lnight":dict(ROAD=50,RAIL=50,AIR=50)},"WHO":{"Lden":dict(ROAD=53,RAIL=54,AIR=45),"Lnight":dict(ROAD=45,RAIL=44,AIR=40)}}
FL=dict(Lden=49,Lnight=44); res={}
p=R["pop"].values
for sc in TH:
  for ind in("Lden","Lnight"):
    S={}
    for s in("ROAD","RAIL","AIR"):
        l,e=lev[s,ind]; th=TH[sc][ind][s]; st=np.where(np.isnan(l),2,np.where(l>=th,1,0)); 
        if s=="AIR": st=np.where(l==-1,0 if FL[ind]<=th else 2,st)
        S[s]=st
    M=np.stack(list(S.values())); nE=(M==1).sum(0); nU=(M==2).sum(0); cE=nE>0; cU=~cE&(nU>0)
    print(f"{sc} {ind}: E {p[cE].sum():,.0f} ({p[cE].sum()/T:.1%}) U {p[cU].sum():,.0f} max {(p[cE].sum()+p[cU].sum())/T:.1%} multi>= {p[nE>1].sum():,.0f} ({p[nE>1].sum()/T:.1%}) | "+", ".join(f"{s} {p[S[s]==1].sum():,.0f} ({p[S[s]==1].sum()/T:.1%})" for s in S))
    meas=np.zeros(len(R),bool)
    for s in S: meas|=(S[s]==1)&~lev[s,ind][1]
    res[sc,ind]=(cE,cU,nE,S); print("   E only from estimates",round(p[cE&~meas].sum()), " max ward U share",round((pd.Series(p*cU).groupby(R.WD22NM).sum()/pd.Series(p).groupby(R.WD22NM).sum()).max()*100,3))
g=lambda m: pd.Series(p*m).groupby(R.WD22NM).sum()
cE,cU,nE,S=res["END","Lden"]; cN=res["END","Lnight"][0]
ex=np.max([np.where(S[s]==1,lev[s,"Lden"][0]-55,0) for s in S],axis=0)
w=pd.DataFrame({"T":g(1),"C2":g(cE)}); w["C1"]=g(ex*cE)/w.C2; w["C3"]=w.C2/w["T"]; w["C4"]=g(cN)/w["T"]; w["C6"]=g(nE>1)/w.C2; w["air"]=g(S["AIR"]==1)/w["T"]
f=gpd.read_file(f"{D}/out/sensitive_facilities.gpkg").to_crs(27700)
def fac(pt,ind,th):
    m=[]
    for s in("Road_Noise","Rail_Noise"):
        with rasterio.open(f"{D}/raw/{s}_{ind}_England_Round_4_All.tif") as r: a=r.read(1);t=r.transform
        m.append((a,t))
    with rasterio.open(f"{D}/raw/Airport_Noise_Heathrow_{ind}.tif") as r: m.append((r.read(1),r.transform))
    out=[]
    for q in pt:
        h=False
        for a,t in m:
            i0=int((t.f-q.y)/10); j0=int((q.x-t.c)/10)
            for i in range(i0-2,i0+3):
                for j in range(j0-2,j0+3):
                    if 0<=i<a.shape[0] and 0<=j<a.shape[1] and math.hypot(t.c+10*(j+.5)-q.x,t.f-10*(i+.5)-q.y)<=15 and a[i,j]>=th: h=True
        out.append(h)
    return np.array(out)
c=f[f.facility_type!="school"].copy(); c["E"]=fac(c.geometry,"Lnight",50); s=f[f.facility_type=="school"]; sE=fac(s.geometry,"Lden",55)
print("care E",c.E.sum(),"of",len(c),"schools",sE.sum(),"of",len(s)); w["C5"]=c[c.E].groupby("WD22NM").size().reindex(w.index).fillna(0)
k=math.ceil(.95*22)-1; n=w.copy()
for q in("C1","C2","C5"): n[q]=np.minimum(1,w[q]/np.sort(w[q])[k])
w["score"]=100*(.2*n.C1+.25*n.C2+.1*n.C3+.15*n.C4+.2*n.C5+.1*n.C6); w=w.sort_values("score",ascending=False); w["rk"]=range(1,23)
off=pd.read_csv(f"{D}/out/priority_scores_END.csv").set_index("ward"); w["off"]=off.score; w["offr"]=off["rank"]
print(w.round(3).to_string()); print("max score diff",(w.score-w.off).abs().max(),"rank equal",(w.rk==w.offr).all(), "corr C3C4",round(w.C3.corr(w.C4),3))
import pickle; pickle.dump((R[["x","y","b","pop","WD22NM"]],res["END","Lden"][3],res["END","Lnight"][3]),open("ind.pkl","wb"))
