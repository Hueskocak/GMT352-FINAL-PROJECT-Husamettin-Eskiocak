"""GMT 352 · Week 3 · Sensitive facilities (C5) and the official END priority score.

Implements Section 1.2 (sensitive facilities) and Section 10.2-10.3 of the specification.

Facilities
  schools                      : OpenStreetMap (amenity=school), representative points
  hospitals, care accommodation: Ordnance Survey OpenMap Local "Important Building"
                                 (Hospital, Medical Care Accommodation, Hospice), one point per named site,
                                 checked against the CQC register (HSCA Active Locations, 1 December 2026)
Each facility takes the maximum level within 15 m of its point for each source and indicator.

Usage: python facilities_and_scores.py DATA_DIR OUT_DIR
"""
import json
import math
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

DATA, OUT = Path(sys.argv[1]), Path(sys.argv[2])
g = np.load(OUT / "grid_states_END.npz")
ward_id = g["ward_id"]
a, b, c, d, e, f = g["transform"]           # affine (a, b, c, d, e, f)
x0, y1, cell = c, f, a
E, B, U = 1, 0, 2
SOURCES = ("ROAD", "RAIL", "AIRCRAFT")
THR = {"Lden": 55.0, "Lnight": 50.0}           # END reporting thresholds
WEIGHTS = {"C1": 0.20, "C2": 0.25, "C3": 0.10, "C4": 0.15, "C5": 0.20, "C6": 0.10}

wards = gpd.read_file(DATA / "ons/hounslow_wards_2022_bfc.geojson").to_crs(27700)
wards = wards.sort_values("WD22CD").reset_index(drop=True)
wards["wid"] = np.arange(1, len(wards) + 1)

# ---------------------------------------------------------------------------
# Facilities
# ---------------------------------------------------------------------------
osm = gpd.read_file(DATA / "raw/facilities.geojson").to_crs(27700)
schools = osm[osm["amenity"] == "school"].copy()
schools["facility_type"] = "school"
schools["facility_name"] = schools.get("name")
schools["dataset_key"] = "osm-overpass-2026-12-16"
schools["provider"] = "OpenStreetMap contributors"
schools["licence"] = "ODbL"

ib = gpd.read_file(DATA / "osm/hounslow_important_buildings.gpkg").to_crs(27700)
ib = ib[ib["CLASSIFICA"].isin(["Hospital", "Medical Care Accommodation", "Hospice"])].copy()
ib["facility_type"] = np.where(ib["CLASSIFICA"] == "Hospital", "hospital", "nursing_home")
sites = ib.dissolve(by=["DISTNAME", "facility_type"]).reset_index()   # one site per name and type
sites["geometry"] = sites.geometry.representative_point()
sites = sites.rename(columns={"DISTNAME": "facility_name"})
# Two OS "Medical Care Accommodation" sites are not registered with the Care Quality Commission as care
# homes. The CQC register lists only homecare agencies at these addresses, so they are not nursing homes.
NOT_CARE_HOMES = {"Bridgewater House", "Bristol Court"}
missing = NOT_CARE_HOMES - set(sites["facility_name"])
assert not missing, f"expected OS sites not found: {missing}"
sites = sites[~sites["facility_name"].isin(NOT_CARE_HOMES)]
sites["dataset_key"] = "os-openmap-local-tq-2026-10"
sites["provider"] = "Ordnance Survey"
sites["licence"] = "OGL"

fac = pd.concat([schools[["facility_name", "facility_type", "dataset_key", "provider", "licence", "geometry"]],
                 sites[["facility_name", "facility_type", "dataset_key", "provider", "licence", "geometry"]]],
                ignore_index=True)
fac = gpd.GeoDataFrame(fac, geometry="geometry", crs=27700)
fac = gpd.sjoin(fac, wards[["wid", "WD22CD", "WD22NM", "geometry"]], how="inner", predicate="within")
fac = fac.drop(columns="index_right").reset_index(drop=True)
fac["operating_period"] = np.where(fac.facility_type == "school", "day", "day_and_night")

# 15 m search: grid cells whose centres lie within 15 m of the point
r = 15.0
offs = [(dy, dx) for dy in range(-2, 3) for dx in range(-2, 3)]


def cells_near(pt):
    col = int((pt.x - x0) // cell)
    row = int((y1 - pt.y) // cell)
    out = []
    for dy, dx in offs:
        rr, cc = row + dy, col + dx
        cx, cy = x0 + (cc + 0.5) * cell, y1 - (rr + 0.5) * cell
        if math.hypot(cx - pt.x, cy - pt.y) <= r and 0 <= rr < ward_id.shape[0] and 0 <= cc < ward_id.shape[1]:
            out.append((rr, cc))
    return out


for ind in ("Lden", "Lnight"):
    for src in SOURCES:
        st, lev = g[f"{src}_{ind}"], g[f"level_{src}_{ind}"]
        states, maxima = [], []
        for pt in fac.geometry:
            cs = cells_near(pt)
            ss = [st[p] for p in cs]
            ls = [lev[p] for p in cs if np.isfinite(lev[p])]
            states.append("E" if E in ss else ("U" if U in ss else "B"))
            maxima.append(max(ls) if ls else np.nan)
        fac[f"{src}_{ind}_state"] = states
        fac[f"{src}_{ind}_max15m"] = np.round(maxima, 2)
    cols = [f"{s}_{ind}_state" for s in SOURCES]
    fac[f"ALL_{ind}_state"] = fac[cols].apply(lambda r_: "E" if "E" in r_.values else ("B" if all(v == "B" for v in r_.values) else "U"), axis=1)

fac.to_file(OUT / "sensitive_facilities.gpkg", driver="GPKG")
fac.drop(columns="geometry").to_csv(OUT / "sensitive_facilities.csv", index=False)
print("facilities by type:", fac.facility_type.value_counts().to_dict())
print("hospitals and care homes exposed at night (END Lnight):",
      int(((fac.facility_type != "school") & (fac.ALL_Lnight_state == "E")).sum()),
      "of", int((fac.facility_type != "school").sum()))

# ---------------------------------------------------------------------------
# Criteria (Section 10.2) for the END scenario
# ---------------------------------------------------------------------------
s = pd.read_csv(OUT / "ward_summary.csv")
res = pd.read_csv(OUT / "exposure_result_by_ward.csv")
allrows = res[(res.scenario_code == "END") & (res.source_type == "ALL")]
lden = allrows[allrows.indicator == "Lden"].set_index("wid")
lnight = allrows[allrows.indicator == "Lnight"].set_index("wid")
crit = pd.DataFrame({"wid": s.wid, "ward_code": s.WD22CD, "ward": s.WD22NM, "T": s.total_population}).set_index("wid")
crit["C1"] = s.set_index("wid")["c1_severity_END_db"]
crit["C2"] = lden.exposed_min_pop
crit["C3"] = lden.exposed_min_pop / crit["T"]
crit["C4"] = lnight.exposed_min_pop / crit["T"]
care = fac[(fac.facility_type != "school") & (fac.ALL_Lnight_state == "E")].groupby("wid").size()
crit["C5"] = care.reindex(crit.index, fill_value=0)
crit["C6"] = (lden.multi_min_pop / lden.exposed_min_pop).where(lden.exposed_min_pop > 0)
crit["U_Lden"] = lden.unknown_pop / crit["T"]
crit["U_Lnight"] = lnight.unknown_pop / crit["T"]
crit["C2_max"] = lden.exposed_max_pop
crit["C6_multi_max"] = lden.multi_max_pop

# Normalisation: C3, C4, C6 are fractions; C1, C2, C5 use the nearest-rank 95th percentile (Section 10.3)
refs = {}
n = len(crit)
k = math.ceil(0.95 * n)
for cname in ("C1", "C2", "C5"):
    v = np.sort(crit[cname].dropna().values)
    ref = v[k - 1]
    if ref == 0:
        ref = v[v > 0].max() if (v > 0).any() else 0
    refs[cname] = float(ref)
    crit[f"x{cname}"] = np.minimum(1, crit[cname] / ref) if ref > 0 else 0.0
for cname in ("C3", "C4", "C6"):
    crit[f"x{cname}"] = crit[cname]

for cname, w in WEIGHTS.items():
    crit[f"pts_{cname}"] = 100 * w * crit[f"x{cname}"]
crit["score"] = crit[[f"pts_{c}" for c in WEIGHTS]].sum(axis=1)
crit["rank"] = crit["score"].rank(ascending=False, method="min").astype(int)
crit["rank_fraction"] = crit["rank"] / n
crit["priority_level"] = np.select([crit.rank_fraction <= 0.25, crit.rank_fraction <= 0.50],
                                   ["First review", "Second review"], "Routine review")
crit["lower_confidence"] = (crit.U_Lden > 0.05) | (crit.U_Lnight > 0.05)

# Sensitivity: equal weights and entropy weights on the same normalised values (Section 10.4)
X = crit[[f"x{c}" for c in WEIGHTS]].values
crit["score_equal"] = 100 * X.mean(axis=1)
# a constant column carries no information: zero divergence (Section 10.4)
col_sum = X.sum(axis=0)
P = np.divide(X, col_sum, out=np.zeros_like(X), where=col_sum > 0)
with np.errstate(divide="ignore", invalid="ignore"):
    ent = -np.where(P > 0, P * np.log(P), 0).sum(axis=0) / np.log(n)
div = np.where((X.max(axis=0) - X.min(axis=0)) > 0, 1 - ent, 0.0)
w_ent = div / div.sum()
crit["score_entropy"] = 100 * (X * w_ent).sum(axis=1)
for col in ("score_equal", "score_entropy"):
    crit[f"rank_{col[6:]}"] = crit[col].rank(ascending=False, method="min").astype(int)

crit = crit.sort_values("rank")
crit.to_csv(OUT / "priority_scores_END.csv")
json.dump({"weights": WEIGHTS, "scaling_references_p95": refs, "entropy_weights": dict(zip(WEIGHTS, map(float, w_ent))),
           "n_wards": n, "nearest_rank_k": k}, open(OUT / "priority_config.json", "w"), indent=2)

pd.set_option("display.width", 250)
show = crit[["ward", "score", "rank", "priority_level", "C1", "C2", "C3", "C4", "C5", "C6", "rank_equal", "rank_entropy"]].copy()
show["ward"] = show.ward.str.slice(0, 24)
for col in ("score", "C1", "C3", "C4", "C6"):
    show[col] = show[col].round(2 if col != "score" else 1)
show["C2"] = show.C2.round(0).astype(int)
print(show.to_string(index=False))
print("references:", {k_: round(v, 2) for k_, v in refs.items()}, "| entropy weights:", np.round(w_ent, 3))
print("lower-confidence wards:", int(crit.lower_confidence.sum()))
