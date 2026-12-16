"""GMT 352 · Week 3 · Exposure pipeline for the London Borough of Hounslow.

Implements Section 1.2, 1.3 and 6.4 of docs/GMT352_Weeks_1_and_2.md:

1. Read the six Defra Round 4 rasters (road, rail, Heathrow; Lden and Lnight).
2. Give zero-coded road and rail cells an estimated level:
   inside a building -> highest valid level within 20 m of the footprint,
   elsewhere        -> level of the nearest valid cell.
3. Classify every 10 m cell as E, B or U for each source, indicator and scenario.
4. Allocate Census 2021 output-area residents uniformly to the residential building cells of each
   output area (cell centre inside an OS building footprint, non-residential Important Buildings excluded).
5. Aggregate E, B and U residents, multiple-source bounds and C1 severity by ward.

Usage:
    python exposure_pipeline.py DATA_DIR OUT_DIR
DATA_DIR must contain raw/*.tif, ons/hounslow_wards_2022_bfc.geojson,
ons/hounslow_oa21.geojson, ons/census2021_ts001_hounslow_oa.csv and
osm/hounslow_buildings.gpkg and osm/hounslow_important_buildings.gpkg.
"""
import json
import sys
import time
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import rasterize
from rasterio.windows import from_bounds
from scipy import ndimage as ndi

DATA, OUT = Path(sys.argv[1]), Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
T0 = time.time()


def log(msg):
    print(f"[{time.time() - T0:6.1f}s] {msg}", flush=True)


RASTERS = {
    ("ROAD", "Lden"): "Road_Noise_Lden_England_Round_4_All.tif",
    ("ROAD", "Lnight"): "Road_Noise_Lnight_England_Round_4_All.tif",
    ("RAIL", "Lden"): "Rail_Noise_Lden_England_Round_4_All.tif",
    ("RAIL", "Lnight"): "Rail_Noise_Lnight_England_Round_4_All.tif",
    ("AIRCRAFT", "Lden"): "Airport_Noise_Heathrow_Lden.tif",
    ("AIRCRAFT", "Lnight"): "Airport_Noise_Heathrow_Lnight.tif",
}
THRESHOLDS = {  # Section 1.3
    "WHO": {("ROAD", "Lden"): 53, ("ROAD", "Lnight"): 45, ("RAIL", "Lden"): 54, ("RAIL", "Lnight"): 44,
            ("AIRCRAFT", "Lden"): 45, ("AIRCRAFT", "Lnight"): 40},
    "END": {(s, "Lden"): 55 for s in ("ROAD", "RAIL", "AIRCRAFT")} | {(s, "Lnight"): 50 for s in ("ROAD", "RAIL", "AIRCRAFT")},
}
AIRCRAFT_FLOOR = {"Lden": 49.0, "Lnight": 44.0}  # effective cutoffs from the edge inspection (Section 1.2)
RING_M = 20.0
CELL = 10.0
E, B, U = 1, 0, 2  # state codes

# ---------------------------------------------------------------------------
# Common analysis grid: 10 m cells aligned with the Defra lattice, covering the wards
# ---------------------------------------------------------------------------
wards = gpd.read_file(DATA / "ons/hounslow_wards_2022_bfc.geojson").to_crs(27700)
wards = wards.sort_values("WD22CD").reset_index(drop=True)
wards["wid"] = np.arange(1, len(wards) + 1)
minx, miny, maxx, maxy = wards.total_bounds
x0 = np.floor((minx - 5) / CELL) * CELL + 5          # lattice edges end in 5
y1 = np.ceil((maxy - 5) / CELL) * CELL + 5
ncol = int(np.ceil((maxx - x0) / CELL))
nrow = int(np.ceil((y1 - miny) / CELL))
GRID = rasterio.transform.from_origin(x0, y1, CELL, CELL)
SHAPE = (nrow, ncol)
log(f"grid {SHAPE[1]} x {SHAPE[0]} cells, origin ({x0}, {y1})")

ward_id = rasterize(((g, i) for g, i in zip(wards.geometry, wards.wid)), out_shape=SHAPE,
                    transform=GRID, fill=0, dtype="int32")
in_borough = ward_id > 0
log(f"{in_borough.sum():,} cell centres inside the 22 wards")

buildings = gpd.read_file(DATA / "osm/hounslow_buildings.gpkg").to_crs(27700)
buildings["bid"] = np.arange(1, len(buildings) + 1)


def read_into_grid(path):
    """Read a raster on its own extent, return (array, transform, nodata)."""
    with rasterio.open(path) as r:
        a = r.read(1).astype("float32")
        return a, r.transform, r.nodata


def crop_to_grid(arr, transform, fill):
    """Place a raster that shares the lattice onto the common grid."""
    out = np.full(SHAPE, fill, dtype=arr.dtype)
    col_off = int(round((transform.c - x0) / CELL))
    row_off = int(round((y1 - transform.f) / CELL))
    r0, c0 = max(0, row_off), max(0, col_off)
    r1, c1 = min(SHAPE[0], row_off + arr.shape[0]), min(SHAPE[1], col_off + arr.shape[1])
    out[r0:r1, c0:c1] = arr[r0 - row_off:r1 - row_off, c0 - col_off:c1 - col_off]
    return out


def estimate_zeros(a, transform):
    """Section 1.2: estimated levels for zero-coded road/rail cells.
    Returns (level, estimated_flag, cut_flag) on the raster's own extent.
    cut_flag marks zeros whose evidence is cut by the raster boundary."""
    zero = a == 0
    valid = a > 0
    # nearest valid level (ties resolved by SciPy's scan order; differences are below one cell)
    dist, (iy, ix) = ndi.distance_transform_edt(zero, return_indices=True)
    level = np.where(zero, a[iy, ix], a)
    rows, cols = np.indices(a.shape)
    to_edge = np.minimum.reduce([rows, cols, a.shape[0] - 1 - rows, a.shape[1] - 1 - cols])
    cut = zero & (to_edge < dist)
    # buildings: highest valid level within 20 m of the footprint
    bid = rasterize(((g, i) for g, i in zip(buildings.geometry, buildings.bid)), out_shape=a.shape,
                    transform=transform, fill=0, dtype="int32")
    r = int(RING_M / CELL)
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
    disk = (yy ** 2 + xx ** 2) <= r ** 2
    vmax = ndi.maximum_filter(np.where(valid, a, -np.inf), footprint=disk, mode="constant", cval=-np.inf)
    ids = np.unique(bid[(bid > 0) & zero])
    ring_max = ndi.maximum(vmax, labels=bid, index=ids) if len(ids) else np.array([])
    near_edge = ndi.minimum(to_edge, labels=bid, index=ids) <= r if len(ids) else np.array([])
    lut_max = np.full(bid.max() + 1, -np.inf, dtype="float64")
    lut_cut = np.zeros(bid.max() + 1, dtype=bool)
    lut_max[ids] = ring_max
    lut_cut[ids] = near_edge
    in_bz = zero & (bid > 0)
    rm = lut_max[bid]
    use_ring = in_bz & np.isfinite(rm)
    level = np.where(use_ring, rm, level)
    # a building whose ring is cut stays U unless a valid ring level already reaches E (decided per threshold later)
    building_cut = in_bz & lut_cut[bid]
    estimated = zero.copy()
    return level.astype("float32"), estimated, cut, building_cut, use_ring


# ---------------------------------------------------------------------------
# Per-source levels and evidence on the common grid
# ---------------------------------------------------------------------------
layers = {}
for (src, ind), fname in RASTERS.items():
    a, tr, nd = read_into_grid(DATA / "raw" / fname)
    if src in ("ROAD", "RAIL"):
        level, est, cut, bcut, ring = estimate_zeros(a, tr)
        layers[(src, ind)] = dict(
            level=crop_to_grid(level, tr, np.nan),
            estimated=crop_to_grid(est, tr, False),
            cut=crop_to_grid(cut, tr, False),
            bcut=crop_to_grid(bcut, tr, False),
            ring=crop_to_grid(ring, tr, False),
            inside=crop_to_grid(np.ones_like(a, dtype=bool), tr, False),
            truncated=np.zeros(SHAPE, bool),
        )
        log(f"{src} {ind}: {int((a == 0).sum()):,} zero cells estimated "
            f"({int(ring.sum()):,} from building rings), {int(cut.sum()):,} cut by the extent")
    else:
        miss = ~(a > 0)  # NoData sentinel inside the Heathrow extract = truncated below the floor
        layers[(src, ind)] = dict(
            level=crop_to_grid(np.where(miss, np.nan, a), tr, np.nan),
            estimated=np.zeros(SHAPE, bool),
            cut=np.zeros(SHAPE, bool),
            bcut=np.zeros(SHAPE, bool),
            ring=np.zeros(SHAPE, bool),
            inside=crop_to_grid(np.ones_like(a, dtype=bool), tr, False),
            truncated=crop_to_grid(miss, tr, False),
        )
        log(f"{src} {ind}: {int(miss.sum()):,} truncated cells (floor {AIRCRAFT_FLOOR[ind]} dB)")


def state(src, ind, scen):
    L = layers[(src, ind)]
    t = THRESHOLDS[scen][(src, ind)]
    s = np.full(SHAPE, U, dtype="int8")
    lev = L["level"]
    known = L["inside"] & np.isfinite(lev) & ~L["cut"]
    s[known & (lev >= t)] = E
    s[known & (lev < t)] = B
    # building whose 20 m ring is cut by the extent: U unless the available ring already reaches the threshold
    s[L["bcut"] & ~(np.nan_to_num(lev, nan=-1) >= t)] = U
    if src == "AIRCRAFT":
        tr_ = L["inside"] & L["truncated"]
        s[tr_] = B if AIRCRAFT_FLOOR[ind] <= t else U
    s[~L["inside"]] = U
    return s


# ---------------------------------------------------------------------------
# Population: Census 2021 output areas -> residential building cells (uniform within each output area)
# ---------------------------------------------------------------------------
oa = gpd.read_file(DATA / "ons/hounslow_oa21.geojson").to_crs(27700)
pop = pd.read_csv(DATA / "ons/census2021_ts001_hounslow_oa.csv")
oa = oa.merge(pop, on="OA21CD", how="left")
# Output areas follow the extent of the realm (to the middle of the Thames); wards are clipped to the bank.
# Clip output areas to the ward layer so that residents are allocated to land only.
land = wards.union_all()
oa["geometry"] = oa.geometry.intersection(land)
oa = oa[~oa.geometry.is_empty].copy()
assert oa["POP2021"].notna().all(), "missing Census population"
oa["oid"] = np.arange(1, len(oa) + 1)
oa_id = rasterize(((g, i) for g, i in zip(oa.geometry, oa.oid)), out_shape=SHAPE, transform=GRID, fill=0, dtype="int32")
ncells = np.bincount(oa_id.ravel(), minlength=len(oa) + 1)
missing = oa[ncells[oa.oid] == 0]
for _, row in missing.iterrows():  # tiny output areas without a cell centre: use the representative point
    p = row.geometry.representative_point()
    c, r_ = int((p.x - x0) // CELL), int((y1 - p.y) // CELL)
    oa_id[r_, c] = row.oid

# Residents live in buildings, not on roads or in parks: allocate each output area's residents
# uniformly to its residential building cells (cell centre inside a building footprint).
# Non-residential Important Buildings (schools, places of worship, stations, airport buildings, ...)
# are excluded; care homes and hospices stay residential because Census usual residents include them.
# Fallbacks per output area: any building cell, then every cell of the output area.
ib = gpd.read_file(DATA / "osm/hounslow_important_buildings.gpkg").to_crs(27700)
non_res = ib[~ib["CLASSIFICA"].isin(["Medical Care Accommodation", "Hospice"])]
bmask = rasterize(((g, 1) for g in buildings.geometry), out_shape=SHAPE, transform=GRID, fill=0, dtype="uint8").astype(bool)
nrmask = rasterize(((g, 1) for g in non_res.geometry), out_shape=SHAPE, transform=GRID, fill=0, dtype="uint8").astype(bool)
res_cells = bmask & ~nrmask
n_res = np.bincount(oa_id.ravel(), weights=res_cells.ravel(), minlength=len(oa) + 1)
n_bld = np.bincount(oa_id.ravel(), weights=bmask.ravel(), minlength=len(oa) + 1)
n_all = np.bincount(oa_id.ravel(), minlength=len(oa) + 1)
level_used = np.where(n_res > 0, 2, np.where(n_bld > 0, 1, 0))      # 2 residential, 1 any building, 0 all cells
weight = np.where(level_used[oa_id] == 2, res_cells, np.where(level_used[oa_id] == 1, bmask, True)).astype(float)
denom = np.where(level_used == 2, n_res, np.where(level_used == 1, n_bld, n_all))
per_cell = np.zeros(len(oa) + 1)
per_cell[oa.oid] = oa.POP2021.values / denom[oa.oid]
cell_pop = per_cell[oa_id] * weight
cell_pop[oa_id == 0] = 0.0
log(f"population allocated: {cell_pop.sum():,.0f} of {oa.POP2021.sum():,} residents to "
    f"{int((cell_pop > 0).sum()):,} residential building cells; output areas without residential "
    f"building cells: {int((level_used[oa.oid] < 2).sum())} ({len(missing)} small output areas placed by representative point)")
outside = cell_pop[~in_borough].sum()
if outside > 0.5:
    log(f"note: {outside:,.0f} residents fall on cells outside the ward layer")

# ---------------------------------------------------------------------------
# Aggregation by ward (Section 6.4)
# ---------------------------------------------------------------------------
nW = len(wards) + 1
wsum = lambda m: np.bincount(ward_id.ravel(), weights=(cell_pop * m).ravel(), minlength=nW)
total = wsum(np.ones(SHAPE))
rows = []
severity = {}
estimated_share = {}
for scen in ("WHO", "END"):
    for ind in ("Lden", "Lnight"):
        st = {src: state(src, ind, scen) for src in ("ROAD", "RAIL", "AIRCRAFT")}
        for src, s in st.items():
            e, b, u = wsum(s == E), wsum(s == B), wsum(s == U)
            for w in range(1, nW):
                rows.append((w, scen, ind, src, e[w], u[w], e[w] + u[w], b[w], None, None))
        stack = np.stack(list(st.values()))
        nE, nU = (stack == E).sum(0), (stack == U).sum(0)
        comb = np.where(nE > 0, E, np.where(nU == 0, B, U))
        e, b, u = wsum(comb == E), wsum(comb == B), wsum(comb == U)
        mmin, mmax = wsum(nE >= 2), wsum(nE + nU >= 2)
        for w in range(1, nW):
            rows.append((w, scen, ind, "ALL", e[w], u[w], e[w] + u[w], b[w], mmin[w], mmax[w]))
        # share of combined E resting only on estimated levels
        est_only = np.zeros(SHAPE, bool)
        anyE_measured = np.zeros(SHAPE, bool)
        for src, s in st.items():
            isE = s == E
            anyE_measured |= isE & ~layers[(src, ind)]["estimated"]
        est_only = (comb == E) & ~anyE_measured
        estimated_share[(scen, ind)] = wsum(est_only)
        # C1 severity: population-weighted mean of the largest confirmed excess (END, Lden only)
        if ind == "Lden":
            ex = np.zeros(SHAPE)
            for src in st:
                lev = layers[(src, ind)]["level"]
                ok = np.isfinite(lev) & (st[src] == E)
                ex = np.maximum(ex, np.where(ok, lev - THRESHOLDS[scen][(src, ind)], 0))
            num, den = wsum(np.where(comb == E, ex, 0)), wsum(comb == E)
            severity[scen] = np.divide(num, den, out=np.full(nW, np.nan), where=den > 0)
        log(f"{scen} {ind}: borough E {e[1:].sum():,.0f}, B {b[1:].sum():,.0f}, U {u[1:].sum():,.0f}")

res = pd.DataFrame(rows, columns=["wid", "scenario_code", "indicator", "source_type", "exposed_min_pop",
                                  "unknown_pop", "exposed_max_pop", "below_pop", "multi_min_pop", "multi_max_pop"])
res = res.merge(wards[["wid", "WD22CD", "WD22NM"]], on="wid")
res.to_csv(OUT / "exposure_result_by_ward.csv", index=False)

summary = wards[["wid", "WD22CD", "WD22NM"]].copy()
summary["total_population"] = total[summary.wid]
for scen in ("WHO", "END"):
    summary[f"c1_severity_{scen}_db"] = severity[scen][summary.wid]
    for ind in ("Lden", "Lnight"):
        a = res[(res.scenario_code == scen) & (res.indicator == ind) & (res.source_type == "ALL")].set_index("wid")
        summary[f"{scen}_{ind}_E"] = a.exposed_min_pop.reindex(summary.wid).values
        summary[f"{scen}_{ind}_U"] = a.unknown_pop.reindex(summary.wid).values
        summary[f"{scen}_{ind}_U_share"] = summary[f"{scen}_{ind}_U"] / summary.total_population
        summary[f"{scen}_{ind}_E_estimated_only"] = estimated_share[(scen, ind)][summary.wid]
summary.to_csv(OUT / "ward_summary.csv", index=False)

# checks: E + B + U = total for every row
chk = res.assign(tot=res.exposed_min_pop + res.below_pop + res.unknown_pop).merge(summary[["wid", "total_population"]], on="wid")
worst = (chk.tot - chk.total_population).abs().max()
log(f"largest |E + B + U - total| over {len(chk)} rows: {worst:.6f}")
json.dump({"grid_cells": int(in_borough.sum()), "residents_allocated": float(cell_pop.sum()),
           "residents_in_wards": float(total[1:].sum()), "max_balance_error": float(worst)},
          open(OUT / "pipeline_checks.json", "w"), indent=2)
np.savez_compressed(OUT / "grid_states_END.npz", ward_id=ward_id, cell_pop=cell_pop.astype("float32"),
                    **{f"{s}_{i}": state(s, i, "END") for s in ("ROAD", "RAIL", "AIRCRAFT") for i in ("Lden", "Lnight")},
                    **{f"level_{s}_{i}": layers[(s, i)]["level"] for s in ("ROAD", "RAIL", "AIRCRAFT") for i in ("Lden", "Lnight")},
                    transform=np.array(GRID)[:6])
log("done")
