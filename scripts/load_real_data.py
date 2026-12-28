"""GMT 352 · Week 3 · Load the real Hounslow data and results into PostGIS.

Loads (is_synthetic = false):
  analysis_zone       22 wards (ONS, December 2022)
  population_grid     777 Census 2021 output areas, clipped to the ward land layer
  noise_polygon       5 dB bands of the six original Defra rasters inside the borough
  sensitive_facility  OSM schools, Ordnance Survey hospitals and care accommodation
  analysis_run        one END and one WHO run
  config_version      the default fixed-weight configuration calibrated on the END run
  exposure_assessment 22 wards x 2 runs
  exposure_result     E, B, U by ward, scenario, indicator and source
  priority_assessment official END scores and two sensitivity rankings

Usage: python load_real_data.py DATA_DIR OUT_DIR "postgresql connection string"
"""
import json
import sys
import uuid
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import psycopg
import rasterio
from rasterio.features import shapes
from shapely.geometry import shape, MultiPolygon

DATA, OUT, DSN = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
REF_YEAR = 2021
RUN_END = uuid.UUID("2021e0d0-0000-4000-8000-000000000001")
RUN_WHO = uuid.UUID("2021e0d0-0000-4000-8000-000000000002")
THRESHOLDS = {
    "END": {"Lden": {"ROAD": 55, "RAIL": 55, "AIRCRAFT": 55}, "Lnight": {"ROAD": 50, "RAIL": 50, "AIRCRAFT": 50}},
    "WHO": {"Lden": {"ROAD": 53, "RAIL": 54, "AIRCRAFT": 45}, "Lnight": {"ROAD": 45, "RAIL": 44, "AIRCRAFT": 40}},
}
RASTERS = {
    ("ROAD", "Lden"): "Road_Noise_Lden_England_Round_4_All.tif",
    ("ROAD", "Lnight"): "Road_Noise_Lnight_England_Round_4_All.tif",
    ("RAIL", "Lden"): "Rail_Noise_Lden_England_Round_4_All.tif",
    ("RAIL", "Lnight"): "Rail_Noise_Lnight_England_Round_4_All.tif",
    ("AIRCRAFT", "Lden"): "Airport_Noise_Heathrow_Lden.tif",
    ("AIRCRAFT", "Lnight"): "Airport_Noise_Heathrow_Lnight.tif",
}
INPUTS = {
    "wards": "ONS Wards (December 2022) Boundaries UK BFC",
    "population": "ONS Census 2021 TS001 usual residents by output area (Nomis NM_2021_1); OA 2021 BFE V9 clipped to wards",
    "noise": {f"{s}_{i}": f for (s, i), f in RASTERS.items()},
    "noise_provider": "Defra Strategic Noise Mapping Round 4 (2021)",
    "facilities": "OpenStreetMap schools (Overpass, 16 Dec 2026); Ordnance Survey OpenMap Local Important Building, checked against the CQC register (1 Dec 2026)",
    "buildings": "Ordnance Survey OpenMap Local Building (TQ)",
}


def mp(geom):
    """Valid MultiPolygon WKB for PostGIS."""
    geom = geom.buffer(0) if not geom.is_valid else geom
    if geom.geom_type == "Polygon":
        geom = MultiPolygon([geom])
    elif geom.geom_type == "GeometryCollection":
        geom = MultiPolygon([g for g in geom.geoms if g.geom_type == "Polygon"])
    return geom.wkb


wards = gpd.read_file(DATA / "ons/hounslow_wards_2022_bfc.geojson").to_crs(27700).sort_values("WD22CD").reset_index(drop=True)
oa = gpd.read_file(DATA / "ons/hounslow_oa21.geojson").to_crs(27700)
oa = oa.merge(pd.read_csv(DATA / "ons/census2021_ts001_hounslow_oa.csv"), on="OA21CD")
oa["geometry"] = oa.geometry.intersection(wards.union_all())
oa = oa[~oa.geometry.is_empty]
fac = gpd.read_file(OUT / "sensitive_facilities.gpkg").to_crs(27700)
res = pd.read_csv(OUT / "exposure_result_by_ward.csv")
summary = pd.read_csv(OUT / "ward_summary.csv")
scores = pd.read_csv(OUT / "priority_scores_END.csv")
cfg = json.load(open(OUT / "priority_config.json"))
grid = np.load(OUT / "grid_states_END.npz")
a, b, c, d, e, f = grid["transform"]
GRID_T = rasterio.Affine(a, b, c, d, e, f)
in_borough = grid["ward_id"] > 0

with psycopg.connect(DSN, autocommit=False) as con, con.cursor() as cur:
    cur.execute("SET search_path = noise, public")
    cur.execute("""TRUNCATE decision, mitigation_proposal, priority_assessment, exposure_result, exposure_assessment,
                   config_version, analysis_run, citizen_complaint, sensitive_facility, noise_polygon,
                   population_grid, analysis_zone RESTART IDENTITY CASCADE""")

    # 1. wards
    zone = {}
    for _, w in wards.iterrows():
        cur.execute("""INSERT INTO analysis_zone (ward_code, ward_name, borough_name, boundary_year, dataset_key, provider,
                       dataset_version, reference_year, licence, is_synthetic, geom)
                       VALUES (%s, %s, 'Hounslow', 2022, 'ons-wards-dec2022-bfc', 'Office for National Statistics',
                       'December 2022 BFC', 2022, 'OGL v3', false, ST_GeomFromWKB(%s, 27700)) RETURNING zone_id""",
                    (w.WD22CD, w.WD22NM, mp(w.geometry)))
        zone[w.WD22CD] = cur.fetchone()[0]
    print("analysis_zone:", len(zone))

    # 2. output areas
    cur.executemany("""INSERT INTO population_grid (cell_code, population, population_type, resolution_m, dataset_key,
                       provider, dataset_version, reference_year, licence, is_synthetic, geom)
                       VALUES (%s, %s, 'residential', NULL, 'census2021-ts001-oa', 'Office for National Statistics',
                       'Census 2021 TS001; OA 2021 BFE V9 clipped to wards', 2021, 'OGL v3', false,
                       ST_GeomFromWKB(%s, 27700))""",
                    [(r.OA21CD, int(r.POP2021), mp(r.geometry)) for r in oa.itertuples()])
    print("population_grid:", len(oa))

    # 3. noise bands from the ORIGINAL raster values (no estimates), inside the borough
    n_poly = 0
    x0, y1 = GRID_T.c, GRID_T.f
    for (src, ind), fname in RASTERS.items():
        with rasterio.open(DATA / "raw" / fname) as r:
            arr = r.read(1).astype("float32")
            col_off = int(round((r.transform.c - x0) / 10)); row_off = int(round((y1 - r.transform.f) / 10))
        lev = np.full(in_borough.shape, np.nan, "float32")
        r0, c0 = max(0, row_off), max(0, col_off)
        r1, c1 = min(lev.shape[0], row_off + arr.shape[0]), min(lev.shape[1], col_off + arr.shape[1])
        lev[r0:r1, c0:c1] = arr[r0 - row_off:r1 - row_off, c0 - col_off:c1 - col_off]
        ok = (lev > 0) & in_borough
        lo = float(np.floor(np.nanmin(np.where(ok, lev, np.nan))))
        edges = [lo] + [x for x in range(40, 90, 5) if x > lo]
        band = np.digitize(np.where(ok, lev, -1), edges).astype("int16")
        band[~ok] = 0
        rows = []
        for geom, v in shapes(band, mask=band > 0, transform=GRID_T, connectivity=4):
            i = int(v) - 1
            upper = edges[i + 1] if i + 1 < len(edges) else None
            rows.append((src, ind, edges[i], upper, mp(shape(geom))))
        cur.executemany("""INSERT INTO noise_polygon (source_type, indicator, db_lower, db_upper, resolution_m, dataset_key,
                           provider, dataset_version, reference_year, licence, is_synthetic, geom)
                           VALUES (%s, %s, %s, %s, 10, %s, 'Defra', 'Round 4 (2021)', 2021, 'OGL v3', false,
                           ST_GeomFromWKB(%s, 27700))""",
                        [(s_, i_, lo_, up_, fname, g_) for s_, i_, lo_, up_, g_ in rows])
        n_poly += len(rows)
    print("noise_polygon:", n_poly)

    # 4. facilities
    cur.executemany("""INSERT INTO sensitive_facility (zone_id, facility_name, facility_type, operating_period, dataset_key,
                       provider, dataset_version, reference_year, licence, is_synthetic, geom)
                       VALUES (%s, %s, %s, %s, %s, %s, '2026 snapshot', 2026, %s, false, ST_GeomFromWKB(%s, 27700))""",
                    [(zone[r.WD22CD], r.facility_name, r.facility_type, r.operating_period, r.dataset_key, r.provider,
                      r.licence, r.geometry.wkb) for r in fac.itertuples()])
    print("sensitive_facility:", len(fac))

    # 5. runs
    for run, scen in ((RUN_END, "END"), (RUN_WHO, "WHO")):
        cur.execute("""INSERT INTO analysis_run (run_id, scenario_code, reference_year, study_area, boundary_year,
                       population_type, thresholds, input_versions, processing_version, is_synthetic)
                       VALUES (%s, %s, 2021, 'London Borough of Hounslow (E09000018)', 2022, 'residential', %s, %s,
                       'exposure_pipeline.py week3-v1', false)""",
                    (run, scen, json.dumps(THRESHOLDS[scen]), json.dumps(INPUTS)))

    # 6. default configuration calibrated on the END run
    cur.execute("""INSERT INTO config_version (baseline_run_id, baseline_scenario_code, fixed_weights, scaling_references,
                   classification_settings, scope, evidence, changed_by, change_reason, is_synthetic)
                   VALUES (%s, 'END', %s, %s, %s, 'Hounslow residential END ranking', %s, 'planner_default',
                   'Initial fixed weights from Section 10.2; references frozen from the 2021 END baseline', false)
                   RETURNING config_version""",
                (RUN_END, json.dumps(cfg["weights"]),
                 json.dumps({"rule": "nearest-rank p95", **cfg["scaling_references_p95"]}),
                 json.dumps({"lower_confidence_limit": 0.05, "classes": [0.25, 0.50]}),
                 json.dumps({"sources": ["Ruiz-Padillo et al. 2016", "Schiavoni et al. 2015", "Clark et al. 2023"]})))
    cfg_id = cur.fetchone()[0]

    # 7-8. assessments and results
    assess = {}
    for run, scen in ((RUN_END, "END"), (RUN_WHO, "WHO")):
        for s in summary.itertuples():
            nfac = int(((fac.WD22CD == s.WD22CD) & (fac[f"ALL_Lnight_state"] == "E") & (fac.facility_type != "school")).sum()) \
                if scen == "END" else None
            sev = getattr(s, f"c1_severity_{scen}_db")
            cur.execute("""INSERT INTO exposure_assessment (zone_id, run_id, scenario_code, total_population,
                           affected_facilities, severity_details, coverage_status, is_synthetic)
                           VALUES (%s, %s, %s, %s, %s, %s, %s, false) RETURNING assessment_id""",
                        (zone[s.WD22CD], run, scen, round(s.total_population, 3), nfac,
                         json.dumps({"c1_mean_excess_db_lden": None if pd.isna(sev) else round(sev, 3)}),
                         "complete" if max(getattr(s, f"{scen}_Lden_U_share"), getattr(s, f"{scen}_Lnight_U_share")) == 0
                         else "partial"))
            assess[(s.WD22CD, scen)] = cur.fetchone()[0]
    rows = []
    for r in res.itertuples():
        mm = None if pd.isna(r.multi_min_pop) else round(r.multi_min_pop, 3)
        mx = None if pd.isna(r.multi_max_pop) else round(r.multi_max_pop, 3)
        emin, unk = round(r.exposed_min_pop, 3), round(r.unknown_pop, 3)
        rows.append((assess[(r.WD22CD, r.scenario_code)], r.source_type, r.indicator, r.scenario_code,
                     emin, unk, emin + unk, round(r.below_pop, 3), mm, mx))
    cur.executemany("""INSERT INTO exposure_result VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, false)""", rows)
    print("exposure_assessment:", len(assess), "| exposure_result:", len(rows))

    # 9. priority scores: official and two sensitivity rankings
    weights_eq = {k: round(1 / 6, 6) for k in cfg["weights"]}
    n_pri = 0
    for s in scores.itertuples():
        aid = assess[(s.ward_code, "END")]
        crit = {k: (None if pd.isna(getattr(s, k)) else round(float(getattr(s, k)), 6)) for k in ("C1", "C2", "C3", "C4", "C5", "C6")}
        contrib = {k: round(float(getattr(s, f"pts_{k}")), 4) for k in ("C1", "C2", "C3", "C4", "C5", "C6")}
        cur.execute("""INSERT INTO priority_assessment (assessment_id, config_version, criterion_values, weights, contributions,
                       result_mode, score, priority_level, lower_confidence, extreme_flag, is_synthetic)
                       VALUES (%s, %s, %s, %s, %s, 'official', %s, %s, %s, 'unknown', false)""",
                    (aid, cfg_id, json.dumps(crit), json.dumps(cfg["weights"]), json.dumps(contrib),
                     round(s.score, 4), s.priority_level, bool(s.lower_confidence)))
        for mode, col, w in (("sensitivity:equal", "score_equal", weights_eq),
                             ("sensitivity:entropy", "score_entropy", cfg["entropy_weights"])):
            cur.execute("""INSERT INTO priority_assessment (assessment_id, config_version, criterion_values, weights,
                           result_mode, score, lower_confidence, is_synthetic)
                           VALUES (%s, %s, %s, %s, %s, %s, %s, false)""",
                        (aid, cfg_id, json.dumps(crit), json.dumps(w), mode, round(getattr(s, col), 4), bool(s.lower_confidence)))
        n_pri += 3
    print("priority_assessment:", n_pri)
    con.commit()
print("real data loaded")
