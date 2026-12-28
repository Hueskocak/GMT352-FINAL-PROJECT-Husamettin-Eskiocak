"""Tests planned in Sections 1.2 and 10.4 of the specification: zero-coded cells, criterion distribution,
hybrid weights, scaling, related criteria, zero-estimation variants, exceptional exposure, the E/B/U
rule and the uniform population allocation.

Usage: python planned_tests.py DATA_DIR      (END scenario unless stated; DATA_DIR as in the Week 3 report)
"""
import math, sys, warnings
import geopandas as gpd, numpy as np, pandas as pd, rasterio
from scipy.spatial import cKDTree
warnings.filterwarnings("ignore")
D = sys.argv[1]
SRC = {"ROAD": "Road_Noise_%s_England_Round_4_All", "RAIL": "Rail_Noise_%s_England_Round_4_All", "AIRCRAFT": "Airport_Noise_Heathrow_%s"}
THR = {"END": {"Lden": (55, 55, 55), "Lnight": (50, 50, 50)}, "WHO": {"Lden": (53, 54, 45), "Lnight": (45, 44, 40)}}
FLOOR = {"Lden": 49, "Lnight": 44}
W = dict(C1=.20, C2=.25, C3=.10, C4=.15, C5=.20, C6=.10)

wards = gpd.read_file(f"{D}/ons/hounslow_wards_2022_bfc.geojson").to_crs(27700)[["WD22NM", "geometry"]]
oa = gpd.read_file(f"{D}/ons/hounslow_oa21.geojson").to_crs(27700)[["OA21CD", "geometry"]].merge(
    pd.read_csv(f"{D}/ons/census2021_ts001_hounslow_oa.csv"), on="OA21CD")
bld = gpd.read_file(f"{D}/osm/hounslow_buildings.gpkg").to_crs(27700)[["geometry"]]
bld["b"] = np.arange(len(bld))
imp = gpd.read_file(f"{D}/osm/hounslow_important_buildings.gpkg").to_crs(27700)
imp = imp[~imp.CLASSIFICA.isin(["Medical Care Accommodation", "Hospice"])][["geometry"]]
x0, y0, x1, y1 = wards.total_bounds
X, Y = np.meshgrid(np.arange(math.floor(x0 / 10) * 10, x1 + 10, 10), np.arange(math.floor(y0 / 10) * 10, y1 + 10, 10))
P = gpd.GeoDataFrame(geometry=gpd.points_from_xy(X.ravel(), Y.ravel()), crs=27700)
for layer, how in ((wards, "inner"), (oa[["OA21CD", "POP2021", "geometry"]], "left"), (bld, "left")):
    P = P.sjoin(layer, predicate="within", how=how).drop(columns="index_right")
    P = P[~P.index.duplicated(keep="last")]
P["res"] = P.b.notna() & ~P.index.isin(P[["geometry"]].sjoin(imp, predicate="within").index) & P.OA21CD.notna()
n = P[P.res].groupby("OA21CD").size()
P["pop"] = np.where(P.res, P.POP2021 / P.OA21CD.map(n), 0.0)
P = P.reset_index(drop=True)
xy, pop, T = np.c_[P.geometry.x, P.geometry.y], P["pop"].values, P["pop"].sum()
cells_of = P.groupby("b").indices          # row positions of every building

raw = {}
for s, f in SRC.items():
    for ind in ("Lden", "Lnight"):
        with rasterio.open(f"{D}/raw/{f % ind}.tif") as r:
            a, t = r.read(1).astype(float), r.transform
        i, j = ((t.f - xy[:, 1]) / 10).astype(int), ((xy[:, 0] - t.c) / 10).astype(int)
        ins = (i >= 0) & (i < a.shape[0]) & (j >= 0) & (j < a.shape[1])
        v = np.full(len(P), np.nan); v[ins] = a[i[ins], j[ins]]
        ii, jj = np.nonzero(a > 0)
        raw[s, ind] = dict(v=v, tree=cKDTree(np.c_[t.c + 10 * (jj + .5), t.f - 10 * (ii + .5)]), val=a[ii, jj],
                           edge=np.minimum.reduce([i, j, a.shape[0] - 1 - i, a.shape[1] - 1 - j]) * 10.0)


def levels(s, ind, ring=20, agg=np.max, strict=False):
    d = raw[s, ind]; v = d["v"].copy()
    if s == "AIRCRAFT":
        return np.where(np.isnan(v), np.nan, np.where(v > 0, v, -1)), np.zeros(len(v), bool)
    z = np.nonzero(v == 0)[0]
    if strict:
        v[z] = np.nan; return v, np.isin(np.arange(len(v)), z)
    dist, q = d["tree"].query(xy[z]); est = d["val"][q]; est[d["edge"][z] < dist] = np.nan
    pos = {k: m for m, k in enumerate(z)}
    for b in np.unique(P.b.values[z][~np.isnan(P.b.values[z])]):
        c = cells_of[b]; idx = {m for h in d["tree"].query_ball_point(xy[c], ring + 1e-4) for m in h}
        if idx:
            val = agg(d["val"][list(idx)])
            for k in c:
                if k in pos: est[pos[k]] = val
    v[z] = est; e = np.zeros(len(v), bool); e[z] = True
    return v, e


def states(lev, ind, scen="END"):
    out = []
    for (s, th) in zip(SRC, THR[scen][ind]):
        l = lev[s, ind][0]; st = np.where(np.isnan(l), 2, np.where(l >= th, 1, 0))
        if s == "AIRCRAFT": st = np.where(l == -1, 0 if FLOOR[ind] <= th else 2, st)
        out.append(st)
    return np.stack(out)


g = lambda m: pd.Series(pop * m).groupby(P.WD22NM).sum()
C5 = pd.read_csv(f"{D}/out/priority_scores_END.csv").set_index("ward").C5


def criteria(lev):
    S, N = states(lev, "Lden"), states(lev, "Lnight"); nE = (S == 1).sum(0); e = nE > 0; en = (N == 1).any(0)
    ex = np.max([np.where(S[k] == 1, lev[s, "Lden"][0] - 55, 0) for k, s in enumerate(SRC)], axis=0)
    c = pd.DataFrame({"T": g(1), "C2": g(e)}); c["C1"] = g(ex * e) / c.C2; c["C3"] = c.C2 / c["T"]; c["C4"] = g(en) / c["T"]
    c["C5"] = C5.reindex(c.index); c["C6"] = g(nE > 1) / c.C2
    u = lambda M: g(((M == 1).sum(0) == 0) & (M == 2).any(0)) / c["T"]
    return c, pop[e].sum() / T, pop[en].sum() / T, max(u(S).max(), u(N).max()), pop[((S == 1).sum(0) == 0) & (S == 2).any(0)].sum() / T


def scale(c, q=.95):
    x = c[list(W)].copy(); k = math.ceil(q * len(c)) - 1
    for m in ("C1", "C2", "C5"): x[m] = np.minimum(1, c[m] / np.sort(c[m])[k])
    return x


rank = lambda x, w: (sum(w[k] * x[k] for k in w) / sum(w.values())).rank(ascending=False, method="min").astype(int)
base = {(s, i): levels(s, i) for s in SRC for i in ("Lden", "Lnight")}
c, *b0 = criteria(base); x = scale(c); r0 = rank(x, W); top = lambda r: list(r.sort_values().index[:5])
off = pd.read_csv(f"{D}/out/priority_scores_END.csv").set_index("ward").reindex(r0.index)
assert (off["rank"] == r0).all() and (100 * sum(W[k] * x[k] for k in W) - off.score).abs().max() < 0.02, "does not reproduce the official ranking"
print("official order:", top(r0))

print("\n1. Zero-coded cells inside the wards (share of cells; of the zero cells: estimated E, B, left U)")
for s in ("ROAD", "RAIL"):
    for i in ("Lden", "Lnight"):
        z = raw[s, i]["v"] == 0; l = base[s, i][0]; isb = P.b.notna().values
        for nm, m in (("building", z & isb), ("other", z & ~isb)):
            row = [f"{sc} E {np.mean(l[m] >= THR[sc][i][list(SRC).index(s)]):.1%}" for sc in ("END", "WHO")]
            print(f"  {s:4} {i:6} {nm:8} {m.sum():>7,} cells ({m.mean():.1%} of all)  " + "  ".join(row) + f"  U {np.isnan(l[m]).mean():.2%}  median level {np.nanmedian(l[m]):.1f} dB")
print("\n2. Raw criteria (minimum, median, maximum)")
print(c[list(W)].agg(["min", "median", "max"]).round(3).to_string())
X = x.values; p = X / X.sum(0); d = 1 + np.where(p > 0, p * np.log(np.where(p > 0, p, 1)), 0).sum(0) / math.log(len(X)); wE = d / d.sum()
R = pd.DataFrame({round(a, 2): rank(x, {k: a * W[k] + (1 - a) * e for k, e in zip(W, wE)}) for a in np.arange(0, 1.001, .05)})
print("\n3. Hybrid weights, 21 combinations: first place", sorted({R[a].idxmin() for a in R}), "| wards ever in the top five:", sorted({w for a in R for w in top(R[a])}))
print("   smallest share of fixed weights that keeps the official top five:", min(a for a in R if all(set(top(R[b])) == set(top(r0)) for b in R if b >= a)))
print("\n4. Scaling reference: ", end="")
for nm, q in (("99th percentile", .99), ("maximum", 1.0)):
    r = rank(scale(c, q), W); print(f"{nm}: max rank change {(r - r0).abs().max()}, top five {'same set' if set(top(r)) == set(top(r0)) else top(r)}", end="; ")
rho = c[["C1", "C2", "C3", "C4", "C6"]].corr("spearman"); print("\n\n5. Spearman correlations of 0.80 or higher:", {f"{a}-{b}": round(float(rho.loc[a, b]), 2) for k, a in enumerate(rho) for b in list(rho)[k + 1:] if abs(rho.loc[a, b]) >= .8})
print("   Pearson correlation of C3 and C4:", round(float(c.C3.corr(c.C4)), 2))
for k in W:
    r = rank(x, {m: v for m, v in W.items() if m != k}); print(f"   without {k}: max rank change {(r - r0).abs().max()}, top five {top(r)}")
print("\n6. Zero-estimation variants (END Lden E, Lnight E, largest ward U share, borough Lden U share, ranking)")
for nm, kw in (("official: 20 m maximum", {}), ("20 m mean", dict(agg=np.mean)), ("10 m maximum", dict(ring=10)), ("30 m maximum", dict(ring=30)), ("strict: every estimate U", dict(strict=True))):
    q, e, en, u, ub = criteria({(s, i): levels(s, i, **kw) for s in SRC for i in ("Lden", "Lnight")}); r = rank(scale(q), W)
    print(f"   {nm:25} {e:.1%} {en:.1%} {u:.1%} {ub:.1%} | max rank change {(r - r0).abs().max()}, first five {'same order' if top(r) == top(r0) else top(r)}")
print("\n7. Exceptional exposure: population-weighted 99th percentile by source")
for i in ("Lden", "Lnight"):
    for s in SRC:
        l = np.nan_to_num(base[s, i][0], nan=-1); o = np.argsort(l); cut = l[o][np.searchsorted(np.cumsum(pop[o]), .99 * T)]
        h = g(l >= cut); h = h[h >= 1].sort_values(ascending=False); print(f"   {s:8} {i:6} {cut:.1f} dB: " + ", ".join(f"{k} {v:.0f}" for k, v in h.items()))

print("\n8. E/B/U combination rule against every possible completion of U (27 cases)")
from itertools import product
bad = 0; tally = {"E": 0, "B": 0, "U": 0}; lo = hi = 0
for case in product("EBU", repeat=3):
    k = [case.count(v) for v in "EBU"]; rule = "E" if k[0] else ("B" if k[2] == 0 else "U"); mn, mx = k[0] >= 2, k[0] + k[2] >= 2
    full = [sum(v == "E" for v in f) for f in product(*["EB" if v == "U" else v for v in case])]
    truth = "E" if min(full) > 0 else ("B" if max(full) == 0 else "U")
    bad += rule != truth or mn != (min(full) >= 2) or mx != (max(full) >= 2); tally[rule] += 1; lo += mn; hi += mx
print(f"   {tally}, multiple-source minimum {lo} cases, maximum {hi} cases, mismatches {bad}")

print("\n9. Uniform allocation over every cell of an output area instead of residential buildings")
P["pop"] = np.where(P.OA21CD.notna(), P.POP2021 / P.OA21CD.map(P.groupby("OA21CD").size()), 0.0); pop = P["pop"].values
q, e, en, u, ub = criteria(base); r = rank(scale(q), W); S = states(base, "Lden") == 1
print(f"   Lden E {pop[S.any(0)].sum():,.0f} ({e:.1%}), Lnight E {en:.1%}, road Lden {pop[S[0]].sum() / T:.1%}, two or more sources {pop[S.sum(0) > 1].sum() / T:.1%}, residents outside building cells {pop[~P.res.values].sum() / T:.0%}")
print(f"   max rank change {(r - r0).abs().max()}, first five {'same order' if top(r) == top(r0) else top(r)}")
