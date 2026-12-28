-- =====================================================================
-- GMT 352 · Week 3 · Six queries supporting the use cases (Section 6.5)
-- Q1-Q4 use the real Hounslow data (is_synthetic = false).
-- Q5-Q6 demonstrate the case-handling and decision workflows on labelled synthetic records.
-- =====================================================================
SET search_path = noise, public;
\pset pager off
\pset footer off

-- ---------------------------------------------------------------------
-- Q1 · Exposure and uncertainty by ward (use cases 04 and 19)
-- Shares of residents exposed under END and the WHO interval, with the unknown share.
-- ---------------------------------------------------------------------
\echo '\n=== Q1 · Exposure and uncertainty by ward ==='
WITH r AS (
    SELECT a.zone_id, a.scenario_code, a.total_population AS t, x.indicator,
           x.exposed_min_pop AS e, x.exposed_max_pop AS eu, x.unknown_pop AS u
    FROM exposure_assessment a
    JOIN exposure_result x ON x.assessment_id = a.assessment_id AND x.scenario_code = a.scenario_code
    WHERE NOT a.is_synthetic AND x.source_type = 'ALL'
)
SELECT z.ward_name                                                                   AS ward,
       round(max(t))::int                                                            AS residents,
       round(100 * max(e / t)  FILTER (WHERE scenario_code = 'END' AND indicator = 'Lden'), 1)   AS end_lden_pct,
       round(100 * max(e / t)  FILTER (WHERE scenario_code = 'END' AND indicator = 'Lnight'), 1) AS end_lnight_pct,
       round(100 * max(u / t)  FILTER (WHERE scenario_code = 'END'), 2)                         AS end_unknown_max_pct,
       round(100 * max(e / t)  FILTER (WHERE scenario_code = 'WHO' AND indicator = 'Lnight'), 1)
           || '–' || round(100 * max(eu / t) FILTER (WHERE scenario_code = 'WHO' AND indicator = 'Lnight'), 1)
                                                                                     AS who_lnight_interval_pct
FROM r JOIN analysis_zone z USING (zone_id)
GROUP BY z.ward_name
ORDER BY end_lnight_pct DESC;

-- ---------------------------------------------------------------------
-- Q2 · Multiple-source exposure (use case 04, BR-12)
-- Residents confirmed above 55 dB Lden by each source, the combined count (each person once)
-- and the residents exposed to two or more sources.
-- ---------------------------------------------------------------------
\echo '\n=== Q2 · Multiple-source exposure, END Lden ==='
SELECT z.ward_name AS ward,
       round(max(x.exposed_min_pop) FILTER (WHERE x.source_type = 'ROAD'))::int     AS road,
       round(max(x.exposed_min_pop) FILTER (WHERE x.source_type = 'RAIL'))::int     AS rail,
       round(max(x.exposed_min_pop) FILTER (WHERE x.source_type = 'AIRCRAFT'))::int AS aircraft,
       round(max(x.exposed_min_pop) FILTER (WHERE x.source_type = 'ALL'))::int      AS any_source,
       round(max(x.multi_min_pop)   FILTER (WHERE x.source_type = 'ALL'))::int      AS two_or_more_min,
       round(max(x.multi_max_pop)   FILTER (WHERE x.source_type = 'ALL'))::int      AS two_or_more_max,
       round(100 * max(x.multi_min_pop / nullif(x.exposed_min_pop, 0)) FILTER (WHERE x.source_type = 'ALL'), 1)
                                                                                    AS multi_share_of_exposed_pct
FROM exposure_assessment a
JOIN exposure_result x ON x.assessment_id = a.assessment_id AND x.scenario_code = a.scenario_code
JOIN analysis_zone z USING (zone_id)
WHERE NOT a.is_synthetic AND a.scenario_code = 'END' AND x.indicator = 'Lden'
GROUP BY z.ward_name
ORDER BY multi_share_of_exposed_pct DESC
LIMIT 10;

-- ---------------------------------------------------------------------
-- Q3 · Sensitive facilities by outdoor noise within 15 m (use case 05, FR-15)
-- Spatial query: the highest mapped band of each source within 15 m of each site.
-- Hospitals and care homes use Lnight; schools use Lden as an experimental daytime proxy.
-- ---------------------------------------------------------------------
\echo '\n=== Q3 · Sensitive facilities, highest band within 15 m ==='
WITH f AS (
    SELECT facility_id, facility_name, facility_type, zone_id, geom,
           CASE WHEN facility_type = 'school' THEN 'Lden' ELSE 'Lnight' END AS indicator
    FROM sensitive_facility WHERE NOT is_synthetic
), lv AS (
    SELECT f.facility_id, p.source_type, max(p.db_lower) AS band_from
    FROM f JOIN noise_polygon p
      ON NOT p.is_synthetic AND p.indicator = f.indicator AND ST_DWithin(f.geom, p.geom, 15)
    GROUP BY f.facility_id, p.source_type
), ranked AS (
    SELECT f.facility_type, coalesce(f.facility_name, '(unnamed)') AS facility, z.ward_name AS ward, f.indicator,
           max(band_from) FILTER (WHERE source_type = 'ROAD')     AS road_db,
           max(band_from) FILTER (WHERE source_type = 'RAIL')     AS rail_db,
           max(band_from) FILTER (WHERE source_type = 'AIRCRAFT') AS aircraft_db,
           max(band_from)                                        AS loudest_band_from_db,
           row_number() OVER (PARTITION BY f.facility_type ORDER BY max(band_from) DESC NULLS LAST, f.facility_name) AS rk
    FROM f LEFT JOIN lv USING (facility_id) JOIN analysis_zone z USING (zone_id)
    GROUP BY f.facility_id, f.facility_type, f.facility_name, z.ward_name, f.indicator
)
SELECT facility_type, rk AS "rank", facility, ward, indicator, road_db, rail_db, aircraft_db, loudest_band_from_db,
       loudest_band_from_db >= CASE WHEN indicator = 'Lnight' THEN 50 ELSE 55 END AS above_end_threshold
FROM ranked WHERE rk <= 5 OR facility_type <> 'school'
ORDER BY facility_type, rk;

\echo '\n--- Q3b · Share of schools above 55 dB Lden within 15 m ---'
SELECT count(*) AS schools,
       count(*) FILTER (WHERE exists (SELECT 1 FROM noise_polygon p WHERE NOT p.is_synthetic AND p.indicator = 'Lden'
                                      AND p.db_lower >= 55 AND ST_DWithin(s.geom, p.geom, 15))) AS above_55_dB,
       round(100.0 * count(*) FILTER (WHERE exists (SELECT 1 FROM noise_polygon p WHERE NOT p.is_synthetic AND p.indicator = 'Lden'
                                      AND p.db_lower >= 55 AND ST_DWithin(s.geom, p.geom, 15))) / count(*), 1) AS pct
FROM sensitive_facility s WHERE NOT s.is_synthetic AND s.facility_type = 'school';

-- ---------------------------------------------------------------------
-- Q4 · Official ranking against exploratory rankings on the same run (use cases 09, 11; BR-65, NFR-38)
-- ---------------------------------------------------------------------
\echo '\n=== Q4 · Official END ranking and sensitivity rankings ==='
WITH s AS (
    SELECT z.ward_name, p.result_mode, p.score, p.priority_level, p.lower_confidence,
           rank() OVER (PARTITION BY p.result_mode ORDER BY p.score DESC) AS rk
    FROM priority_assessment p
    JOIN exposure_assessment a USING (assessment_id)
    JOIN analysis_zone z USING (zone_id)
    WHERE NOT p.is_synthetic AND a.scenario_code = 'END'
)
SELECT ward_name AS ward,
       round(max(score) FILTER (WHERE result_mode = 'official'), 1)            AS official_score,
       max(rk)          FILTER (WHERE result_mode = 'official')                AS official_rank,
       max(priority_level) FILTER (WHERE result_mode = 'official')             AS review_class,
       max(rk)          FILTER (WHERE result_mode = 'sensitivity:equal')       AS equal_weights_rank,
       max(rk)          FILTER (WHERE result_mode = 'sensitivity:entropy')     AS entropy_rank,
       greatest(abs(max(rk) FILTER (WHERE result_mode = 'official') - max(rk) FILTER (WHERE result_mode = 'sensitivity:equal')),
                abs(max(rk) FILTER (WHERE result_mode = 'official') - max(rk) FILTER (WHERE result_mode = 'sensitivity:entropy')))
                                                                               AS largest_rank_shift,
       bool_or(lower_confidence)                                               AS lower_confidence
FROM s GROUP BY ward_name
ORDER BY official_rank;

\echo '\n--- Q4b · Governance check: official scores whose configuration lacks an independent approval (expected: none) ---'
SELECT count(*) AS official_rows_without_approval
FROM priority_assessment p
WHERE p.result_mode = 'official' AND p.score IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM decision d WHERE d.config_version = p.config_version AND d.decision_type = 'approve');

-- ---------------------------------------------------------------------
-- Q5 · Complaints sharing a field investigation, compared with the noise map (use cases 06-08; BR-70, BR-25)
-- Synthetic complaints. One set of findings per lead; distinct private codes and outcomes per complaint.
-- ---------------------------------------------------------------------
\echo '\n=== Q5 · Shared investigations (synthetic complaints) ==='
SELECT lead.complaint_id                                  AS lead_id,
       z.ward_name                                        AS ward,
       lead.investigation ->> 'evidence_ref'              AS evidence_ref,
       coalesce(lead.investigation ->> 'findings', '(in progress)') AS shared_findings,
       count(m.*)                                         AS complaints_in_group,
       count(DISTINCT m.tracking_code_hash)               AS distinct_tracking_codes,
       count(*) FILTER (WHERE m.status = 'Closed')        AS closed,
       count(*) FILTER (WHERE m.status <> lead.status)    AS diverging_status,
       (SELECT max(p.db_lower) FROM noise_polygon p
         WHERE NOT p.is_synthetic AND p.source_type = 'AIRCRAFT' AND p.indicator = 'Lden'
           AND ST_Intersects(p.geom, lead.geom))          AS mapped_aircraft_lden_from_db
FROM citizen_complaint lead
JOIN citizen_complaint m ON m.investigation_group_id = lead.complaint_id
JOIN analysis_zone z ON z.zone_id = lead.zone_id
WHERE lead.investigation IS NOT NULL
GROUP BY lead.complaint_id, z.ward_name, lead.investigation, lead.status, lead.geom
ORDER BY complaints_in_group DESC, lead.complaint_id;

\echo '\n--- Q5b · Complaints never change the official score (expected: identical scores before and after) ---'
SELECT z.ward_name AS ward, count(c.*) AS complaints, round(p.score, 1) AS official_score
FROM priority_assessment p
JOIN exposure_assessment a USING (assessment_id)
JOIN analysis_zone z USING (zone_id)
LEFT JOIN citizen_complaint c ON c.zone_id = z.zone_id
WHERE NOT p.is_synthetic AND p.result_mode = 'official'
GROUP BY z.ward_name, p.score
ORDER BY complaints DESC, z.ward_name
LIMIT 5;

-- ---------------------------------------------------------------------
-- Q6 · Intervention alternatives and their revision history in the top-ranked ward (use cases 12-16; BR-47, BR-50)
-- Synthetic proposals linked to the real official priority of Hounslow West.
-- ---------------------------------------------------------------------
\echo '\n=== Q6 · Intervention alternatives and revision trace, Hounslow West ==='
WITH RECURSIVE chain AS (
    SELECT proposal_id, project_ref, parent_proposal_id, version_number, status,
           ('v1 ' || status)::text AS history
    FROM mitigation_proposal WHERE parent_proposal_id IS NULL
    UNION ALL
    SELECT m.proposal_id, m.project_ref, m.parent_proposal_id, m.version_number, m.status,
           c.history || ' → v' || m.version_number || ' ' || m.status
    FROM mitigation_proposal m JOIN chain c ON m.parent_proposal_id = c.proposal_id
), latest AS (
    SELECT DISTINCT ON (project_ref) * FROM chain ORDER BY project_ref, version_number DESC
)
SELECT l.project_ref, l.history, m.intervention_type, m.reduction_db,
       to_char(m.estimated_cost, 'FM999,999,999') AS cost_gbp,
       m.definite_benefit_pop, m.possible_benefit_pop,
       CASE WHEN m.definite_benefit_pop > 0
            THEN to_char(m.estimated_cost / m.definite_benefit_pop, 'FM999,999') END AS cost_per_definite_beneficiary,
       m.remaining_exposed_min_pop || '–' || m.remaining_exposed_max_pop AS remaining_exposed,
       (SELECT string_agg(d.decision_type || ' by ' || d.decision_maker_id || ' on ' || to_char(d.decided_at, 'DD Mon'), '; '
                          ORDER BY d.decided_at)
          FROM decision d JOIN chain c2 ON d.proposal_id = c2.proposal_id
         WHERE c2.project_ref = l.project_ref)            AS review_trail
FROM latest l
JOIN mitigation_proposal m ON m.proposal_id = l.proposal_id
JOIN priority_assessment p ON p.priority_id = m.priority_id
JOIN exposure_assessment a ON a.assessment_id = p.assessment_id
JOIN analysis_zone z ON z.zone_id = a.zone_id
WHERE z.ward_name = 'Hounslow West'
ORDER BY (m.estimated_cost / nullif(m.definite_benefit_pop, 0)) NULLS LAST;
