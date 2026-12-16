"""GMT 352 · Week 3 · Labelled synthetic records (Section 6.5).

Adds at least 200 rows with is_synthetic = true to each of the 12 tables, respecting every
constraint of sql/01_schema.sql. Run after load_real_data.py. Reproducible (fixed seed).

* Synthetic zones lie in a separate 20 km x 10 km test area (origin 600 000 E, 300 000 N),
  so they never overlap real Hounslow wards.
* Complaints, interventions and decisions are hypothetical by design. They are placed in the
  real Hounslow wards so that the workflow queries can be demonstrated there, and they remain
  labelled synthetic.

Usage: python generate_synthetic.py "postgresql connection string"
"""
import hashlib
import json
import sys
import uuid
from datetime import datetime, timedelta, timezone

import numpy as np
import psycopg
from shapely import wkb as swkb
from shapely.geometry import MultiPolygon, Point, box

DSN = sys.argv[1]
rng = np.random.default_rng(352)
N = 200
UTC = timezone.utc
PLANNERS = [f"planner_{i:02d}" for i in range(1, 6)]
DECIDERS = [f"dm_{i:02d}" for i in range(1, 5)]
OFFICERS = [f"officer_{i:02d}" for i in range(1, 4)]
SRC = ["ROAD", "RAIL", "AIRCRAFT"]


def h(*parts):
    return hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()


def mpoly(g):
    return MultiPolygon([g]).wkb


def rand_dt(start, days):
    return start + timedelta(minutes=int(rng.integers(0, days * 24 * 60)))


def random_point_in(geom):
    minx, miny, maxx, maxy = geom.bounds
    while True:
        p = Point(rng.uniform(minx, maxx), rng.uniform(miny, maxy))
        if geom.contains(p):
            return p


with psycopg.connect(DSN, autocommit=False) as con, con.cursor() as cur:
    cur.execute("SET search_path = noise, public")
    cur.execute("SELECT count(*) FROM analysis_zone WHERE is_synthetic")
    if cur.fetchone()[0]:
        sys.exit("synthetic rows already present: run load_real_data.py first to reset")

    # ------------------------------------------------------------------ 1. zones (20 x 10 grid of 1 km squares)
    zones = []
    for i in range(N):
        cx, cy = 600000 + (i % 20) * 1000, 300000 + (i // 20) * 1000
        g = box(cx, cy, cx + 1000, cy + 1000)
        cur.execute("""INSERT INTO analysis_zone (ward_code, ward_name, borough_name, boundary_year, dataset_key, provider,
                       dataset_version, reference_year, licence, is_synthetic, geom)
                       VALUES (%s, %s, 'Synthetic test area', 2022, 'synthetic-zones', 'GMT352 generator', 'v1', 2021,
                       'synthetic', true, ST_GeomFromWKB(%s, 27700)) RETURNING zone_id""",
                    (f"SYN{i + 1:04d}", f"Synthetic zone {i + 1}", mpoly(g)))
        zones.append((cur.fetchone()[0], g))

    # ------------------------------------------------------------------ 2. population cells (one 1 km cell per zone)
    cur.executemany("""INSERT INTO population_grid (cell_code, population, population_type, resolution_m, dataset_key, provider,
                       dataset_version, reference_year, licence, is_synthetic, geom)
                       VALUES (%s, %s, %s, 1000, 'synthetic-population', 'GMT352 generator', 'v1', 2021, 'synthetic', true,
                       ST_GeomFromWKB(%s, 27700))""",
                    [(f"SYNCELL{i + 1:04d}", int(rng.integers(3000, 18000)), "residential" if i % 10 else "workday", mpoly(g))
                     for i, (_, g) in enumerate(zones)])

    # ------------------------------------------------------------------ 3. noise bands (one band per zone)
    rows = []
    for i, (_, g) in enumerate(zones):
        lo = float(rng.choice([45, 50, 55, 60, 65, 70]))
        x0, y0 = g.bounds[:2]
        rows.append((SRC[i % 3], "Lden" if i % 2 else "Lnight", lo, lo + 5,
                     mpoly(box(x0 + 100, y0 + 100, x0 + 100 + rng.integers(200, 800), y0 + 100 + rng.integers(200, 800)))))
    cur.executemany("""INSERT INTO noise_polygon (source_type, indicator, db_lower, db_upper, resolution_m, dataset_key, provider,
                       dataset_version, reference_year, licence, is_synthetic, geom)
                       VALUES (%s, %s, %s, %s, 10, 'synthetic-noise', 'GMT352 generator', 'v1', 2021, 'synthetic', true,
                       ST_GeomFromWKB(%s, 27700))""", rows)

    # ------------------------------------------------------------------ 4. facilities
    ftypes = ["school"] * 6 + ["hospital", "nursing_home", "nursing_home", "other"]
    rows = []
    for i in range(N):
        zid, g = zones[i]
        t = ftypes[i % len(ftypes)]
        rows.append((zid, f"Synthetic {t.replace('_', ' ')} {i + 1}", t, "day" if t == "school" else "day_and_night",
                     random_point_in(g).wkb))
    cur.executemany("""INSERT INTO sensitive_facility (zone_id, facility_name, facility_type, operating_period, dataset_key,
                       provider, dataset_version, reference_year, licence, is_synthetic, geom)
                       VALUES (%s, %s, %s, %s, 'synthetic-facilities', 'GMT352 generator', 'v1', 2021, 'synthetic', true,
                       ST_GeomFromWKB(%s, 27700))""", rows)

    # ------------------------------------------------------------------ 5. runs (140 END, 60 WHO)
    runs = []
    for i in range(N):
        scen = "END" if i < 140 else "WHO"
        rid = uuid.UUID(int=(int(rng.integers(0, 2 ** 62)) << 64) | i)
        cur.execute("""INSERT INTO analysis_run (run_id, scenario_code, reference_year, study_area, boundary_year,
                       population_type, thresholds, input_versions, processing_version, created_at, is_synthetic)
                       VALUES (%s, %s, %s, 'Synthetic test area', 2022, 'residential', %s, %s, 'synthetic-v1', %s, true)""",
                    (rid, scen, int(rng.choice([2016, 2021, 2026])),
                     json.dumps({"note": "synthetic", "scenario": scen}), json.dumps({"generator": "generate_synthetic.py"}),
                     rand_dt(datetime(2026, 1, 1, tzinfo=UTC), 340)))
        runs.append((rid, scen))
    end_runs = [r for r in runs if r[1] == "END"]

    # ------------------------------------------------------------------ 6. configurations (chain from the real default)
    cur.execute("SELECT config_version FROM config_version WHERE NOT is_synthetic ORDER BY config_version LIMIT 1")
    parent = cur.fetchone()[0]
    configs = []
    for i in range(N):
        w = rng.dirichlet(np.ones(6) * 4)
        w = np.round(w, 4); w[-1] = round(1 - w[:-1].sum(), 4)
        weights = dict(zip(["C1", "C2", "C3", "C4", "C5", "C6"], map(float, w)))
        calibrated = i % 5 != 4                                   # every fifth is an uncalibrated draft
        base = end_runs[i % len(end_runs)][0] if calibrated else None
        refs = {"rule": "nearest-rank p95", "C1": round(float(rng.uniform(5, 12)), 2),
                "C2": int(rng.integers(5000, 18000)), "C5": int(rng.integers(1, 4))} if calibrated else None
        cur.execute("""INSERT INTO config_version (parent_version, baseline_run_id, baseline_scenario_code, fixed_weights,
                       scaling_references, scope, changed_by, change_reason, submitted_at, is_synthetic)
                       VALUES (%s, %s, %s, %s, %s, 'synthetic test', %s, %s, %s, true) RETURNING config_version""",
                    (parent, base, "END" if calibrated else None, json.dumps(weights), json.dumps(refs) if refs else None,
                     PLANNERS[i % 5], f"Synthetic weight test {i + 1}", rand_dt(datetime(2026, 1, 1, tzinfo=UTC), 340)))
        cid = cur.fetchone()[0]
        # the review outcome is fixed now so that official scores only use approved versions (Section 6.3)
        approved = calibrated and i < 60 and rng.random() < 0.6
        configs.append((cid, calibrated, PLANNERS[i % 5], approved, i < 60))
        parent = cid if i % 3 else parent                          # short branches as well as chains
    calibrated_cfgs = [c for c in configs if c[1]]
    approved_cfgs = [c for c in configs if c[3]]

    # ------------------------------------------------------------------ 7-9. assessments, results, priorities
    pri_ids = []
    for i in range(N):
        zid, _ = zones[i]
        rid, scen = runs[i]
        T = int(rng.integers(4000, 18000))
        cur.execute("""INSERT INTO exposure_assessment (zone_id, run_id, scenario_code, total_population, affected_facilities,
                       coverage_status, is_synthetic) VALUES (%s, %s, %s, %s, %s, %s, true) RETURNING assessment_id""",
                    (zid, rid, scen, T, int(rng.integers(0, 4)), rng.choice(["complete", "partial"])))
        aid = cur.fetchone()[0]
        for ind, (elo, ehi) in (("Lden", (0.3, 1.0)), ("Lnight", (0.1, 0.8))):
            e = round(T * rng.uniform(elo, ehi), 1)
            u = round((T - e) * rng.uniform(0, 0.15), 1)
            b = round(T - e - u, 1)
            mmin = round(e * rng.uniform(0, 0.5), 1)
            mmax = round(min(e + u, mmin + rng.uniform(0, 1) * (e + u - mmin)), 1)
            cur.execute("""INSERT INTO exposure_result VALUES (%s, 'ALL', %s, %s, %s, %s, %s, %s, %s, %s, true)""",
                        (aid, ind, scen, e, u, round(e + u, 1), b, mmin, mmax))
        if scen == "END":
            for mode in ("official", "sensitivity:equal") if i < 60 else ("official",):
                cid = (approved_cfgs if mode == "official" else calibrated_cfgs)[i % (len(approved_cfgs) if mode == "official" else len(calibrated_cfgs))][0]
                score = round(float(rng.uniform(15, 95)), 2)
                cur.execute("""INSERT INTO priority_assessment (assessment_id, config_version, result_mode, score,
                               priority_level, lower_confidence, extreme_flag, is_synthetic)
                               VALUES (%s, %s, %s, %s, %s, %s, %s, true) RETURNING priority_id""",
                            (aid, cid, mode, score,
                             None if mode != "official" else rng.choice(["First review", "Second review", "Routine review"]),
                             bool(rng.random() < 0.1), rng.choice(["yes", "no", "unknown"])))
                if mode == "official":
                    pri_ids.append((cur.fetchone()[0], zones[i][1], False))
        else:
            cur.execute("""INSERT INTO priority_assessment (assessment_id, result_mode, exclusion_reason, is_synthetic)
                           VALUES (%s, 'official', 'WHO run: health reference only, no official rank (BR-15)', true)""", (aid,))

    # real official priorities: hypothetical interventions in the top Hounslow wards
    cur.execute("""SELECT p.priority_id, ST_AsBinary(z.geom), z.ward_name FROM priority_assessment p
                   JOIN exposure_assessment a USING (assessment_id) JOIN analysis_zone z USING (zone_id)
                   WHERE NOT p.is_synthetic AND p.result_mode = 'official' ORDER BY p.score DESC LIMIT 8""")
    real_pri = [(pid, swkb.loads(bytes(g)), name) for pid, g, name in cur.fetchall()]

    # ------------------------------------------------------------------ 10-11. proposals and decisions
    itypes = ["noise_barrier", "speed_restriction", "low_noise_surface", "traffic_management"]
    reductions = {"noise_barrier": (5, 10), "speed_restriction": (1, 3), "low_noise_surface": (3, 8), "traffic_management": (1, 4)}
    n_prop = n_dec = 0

    def add_proposal(pid, geom, project, version, parent_id, status, planner, when):
        global n_prop
        it = itypes[int(rng.integers(0, 4))]
        red = round(float(rng.uniform(*reductions[it])), 1)
        reduced = int(rng.integers(300, 6000))
        r3 = int(reduced * (1 if red >= 3 else rng.uniform(0, 0.3)))
        definite = int(reduced * rng.uniform(0.1, 0.6))
        possible = int((reduced - definite) * rng.uniform(0, 0.2))
        rem_min = int(rng.integers(500, 9000)); rem_max = rem_min + int(rng.integers(0, 300))
        c = random_point_in(geom)
        area = c.buffer(float(rng.uniform(80, 300)))
        cur.execute("""INSERT INTO mitigation_proposal (priority_id, project_ref, parent_proposal_id, version_number, source_type,
                       indicator, intervention_type, estimated_cost, currency, reduction_db, reduced_pop, reduced_3db_pop,
                       definite_benefit_pop, possible_benefit_pop, person_db_reduction, remaining_exposed_min_pop,
                       remaining_exposed_max_pop, scenario_details, submitted_by, submitted_at, status, is_synthetic, geom)
                       VALUES (%s, %s, %s, %s, 'ROAD', 'Lden', %s, %s, 'GBP', %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                       true, ST_GeomFromWKB(%s, 27700)) RETURNING proposal_id""",
                    (pid, project, parent_id, version, it, int(rng.integers(20, 900)) * 1000, red, reduced, r3, definite,
                     possible, round(reduced * red, 1), rem_min, rem_max,
                     json.dumps({"assumption": "EEA Transport noise, illustrative reduction"}), planner, when, status,
                     mpoly(area)))
        n_prop += 1
        return cur.fetchone()[0]

    def add_decision(proposal_id, cfg_id, dtype, author, when):
        global n_dec
        dm = next(d for d in rng.permutation(DECIDERS) if d != author)
        publish = dtype in ("approve", "reject") and proposal_id is not None and rng.random() < 0.7
        cur.execute("""INSERT INTO decision (proposal_id, config_version, decision_maker_id, decision_type, justification,
                       public_justification, is_published, decided_at, is_synthetic)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s, true)""",
                    (proposal_id, cfg_id, dm, dtype, f"Synthetic review: {dtype.replace('_', ' ')}",
                     "Summary released after disclosure check" if publish else None, publish, when))
        n_dec += 1

    targets = [(pid, g) for pid, g, _ in real_pri] * 5 + [(pid, g) for pid, g, _ in pri_ids]
    for k in range(140):
        pid, geom = targets[k % len(targets)]
        planner = PLANNERS[k % 5]
        t0 = rand_dt(datetime(2026, 2, 1, tzinfo=UTC), 250)
        project = f"PRJ-{k + 1:04d}"
        if k < 80:   # returned for revision, then a second version
            v1 = add_proposal(pid, geom, project, 1, None, "Revision Requested", planner, t0)
            add_decision(v1, None, "request_revision", planner, t0 + timedelta(days=10))
            final = rng.choice(["Approved", "Rejected", "Submitted"], p=[0.55, 0.25, 0.20])
            v2 = add_proposal(pid, geom, project, 2, v1, final, planner, t0 + timedelta(days=30))
            if final != "Submitted":
                add_decision(v2, None, "approve" if final == "Approved" else "reject", planner, t0 + timedelta(days=45))
        else:        # single version
            final = rng.choice(["Approved", "Rejected", "Submitted"], p=[0.5, 0.25, 0.25])
            v1 = add_proposal(pid, geom, project, 1, None, final, planner, t0)
            if final != "Submitted":
                add_decision(v1, None, "approve" if final == "Approved" else "reject", planner, t0 + timedelta(days=20))
    # simulated independent approval of the real default configuration (Section 6.3)
    cur.execute("SELECT config_version, changed_by FROM config_version WHERE NOT is_synthetic")
    for cid, author in cur.fetchall():
        add_decision(None, cid, "approve", author, datetime(2026, 12, 16, 12, 0, tzinfo=UTC))
    # weight-change decisions: calibrated versions may be approved, drafts are rejected
    for cid, calibrated, author, approved, reviewed in configs:
        if reviewed:
            add_decision(None, cid, "approve" if approved else "reject", author, rand_dt(datetime(2026, 3, 1, tzinfo=UTC), 250))

    # ------------------------------------------------------------------ 12. complaints in the real Hounslow wards
    cur.execute("SELECT zone_id, ST_AsBinary(geom), ward_name FROM analysis_zone WHERE NOT is_synthetic")
    wards = [(zid, swkb.loads(bytes(g)), name) for zid, g, name in cur.fetchall()]
    n_c = 0

    def add_complaint(zid, geom, status, src, lead=None):
        global n_c
        occ = rand_dt(datetime(2026, 9, 1, tzinfo=UTC), 100)
        sub = occ + timedelta(hours=int(rng.integers(1, 72)))
        closed = status in ("Closed", "Rejected")
        res = rng.choice(["Confirmed", "Unconfirmed", "Referred", "Existing Assessment", "Data Update Required"]) if status == "Closed" else None
        cur.execute("""INSERT INTO citizen_complaint (zone_id, source_type, occurred_at, submitted_at, duration_min, description,
                       verified, event_token_hash, tracking_code_hash, status, reviewed_by, investigation_group_id,
                       review_details, resolution_type, outcome_summary, closed_at, is_synthetic, geom)
                       VALUES (%s, %s, %s, %s, %s, %s, true, %s, %s, %s, %s, %s, %s, %s, %s, %s, true, ST_GeomFromWKB(%s, 27700))
                       RETURNING complaint_id""",
                    (zid, src, occ, sub, int(rng.integers(5, 240)), "Synthetic report",
                     h("event", n_c, rng.random()), h("track", n_c, rng.random()), status,
                     None if status == "Submitted" else OFFICERS[n_c % 3], lead,
                     json.dumps({"recommendation": "Field Investigation Recommended"}) if lead else None,
                     res, ("Outcome recorded" if closed else None), (sub + timedelta(days=int(rng.integers(5, 40)))) if closed else None,
                     random_point_in(geom).wkb))
        n_c += 1
        return cur.fetchone()[0]

    # eight shared investigations around the wards with the highest aircraft exposure
    group_wards = [w for w in wards if w[2] in ("Hounslow West", "Cranford", "Hounslow Heath", "Heston Central",
                                                 "Bedfont", "Hounslow Central", "Feltham North", "Isleworth")]
    for gi, (zid, geom, name) in enumerate(group_wards):
        lead_status = "Closed" if gi % 2 == 0 else "Under Investigation"
        lead = add_complaint(zid, geom, lead_status, "AIRCRAFT")
        cur.execute("""UPDATE citizen_complaint SET investigation_group_id = complaint_id, investigation = %s
                       WHERE complaint_id = %s""",
                    (json.dumps({"authorised_by": OFFICERS[gi % 3], "started": "2026-11-0%d" % (gi % 9 + 1),
                                 "findings": "Aircraft events above 70 dB LAmax on arrival" if lead_status == "Closed" else None,
                                 "evidence_ref": f"FIELD-{gi + 1:03d}"}), lead))
        for _ in range(int(rng.integers(9, 15))):
            add_complaint(zid, geom, lead_status if rng.random() < 0.8 else "Under Review", "AIRCRAFT", lead)
    statuses = ["Submitted", "Under Review", "Awaiting Field Investigation", "Closed", "Rejected"]
    while n_c < 220:
        zid, geom, _ = wards[int(rng.integers(0, len(wards)))]
        add_complaint(zid, geom, statuses[int(rng.integers(0, 5))], SRC[int(rng.choice(3, p=[0.55, 0.15, 0.30]))])

    con.commit()
    print(f"synthetic rows added: zones {N}, cells {N}, noise {N}, facilities {N}, runs {N}, configs {N}, "
          f"assessments {N}, proposals {n_prop}, decisions {n_dec}, complaints {n_c}")
