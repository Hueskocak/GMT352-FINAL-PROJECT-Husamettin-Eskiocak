-- =====================================================================
-- GMT 352 · Week 3 · Constraint tests
-- Each test tries to insert a record that the design forbids and expects
-- the database to reject it. Everything runs in one transaction and is
-- rolled back, so the tests leave no data behind.
-- Run:  psql -d gmt352 -f sql/02_constraint_tests.sql
-- =====================================================================
SET search_path = noise, public;
BEGIN;

CREATE TEMP TABLE test_log (n serial, test text, expected text, outcome text);
CREATE TEMP TABLE fx (k text PRIMARY KEY, v bigint);   -- ids of the test fixtures

-- Helper: run a statement that must fail
CREATE FUNCTION pg_temp.expect_error(label text, stmt text) RETURNS void LANGUAGE plpgsql AS $$
BEGIN
    EXECUTE stmt;
    INSERT INTO test_log (test, expected, outcome) VALUES (label, 'rejected', 'FAIL: accepted');
EXCEPTION WHEN OTHERS THEN
    INSERT INTO test_log (test, expected, outcome) VALUES (label, 'rejected', 'PASS: ' || left(SQLERRM, 70));
END $$;

-- Helper: run a statement that must succeed
CREATE FUNCTION pg_temp.expect_ok(label text, stmt text) RETURNS void LANGUAGE plpgsql AS $$
BEGIN
    EXECUTE stmt;
    INSERT INTO test_log (test, expected, outcome) VALUES (label, 'accepted', 'PASS');
EXCEPTION WHEN OTHERS THEN
    INSERT INTO test_log (test, expected, outcome) VALUES (label, 'accepted', 'FAIL: ' || left(SQLERRM, 70));
END $$;

-- ---------------------------------------------------------------------
-- Minimal valid fixtures
-- ---------------------------------------------------------------------
INSERT INTO analysis_zone (ward_code, ward_name, borough_name, boundary_year, dataset_key, provider,
                           dataset_version, reference_year, licence, is_synthetic, geom)
VALUES ('TEST001', 'Test ward', 'Test borough', 2022, 'test', 'test', 'v1', 2021, 'OGL', true,
        ST_Multi(ST_MakeEnvelope(0, 0, 1000, 1000, 27700)));

INSERT INTO analysis_run (run_id, scenario_code, reference_year, study_area, boundary_year, population_type,
                          thresholds, input_versions, processing_version, is_synthetic)
VALUES ('00000000-0000-0000-0000-00000000000e', 'END', 2021, 'test', 2022, 'residential', '{}', '{}', 't', true),
       ('00000000-0000-0000-0000-00000000000f', 'WHO', 2021, 'test', 2022, 'residential', '{}', '{}', 't', true);

INSERT INTO exposure_assessment (zone_id, run_id, scenario_code, total_population, coverage_status, is_synthetic)
SELECT zone_id, '00000000-0000-0000-0000-00000000000e', 'END', 1000, 'complete', true FROM analysis_zone WHERE ward_code = 'TEST001';

INSERT INTO config_version (fixed_weights, scope, changed_by, change_reason, is_synthetic)
VALUES ('{"C1":0.2,"C2":0.25,"C3":0.1,"C4":0.15,"C5":0.2,"C6":0.1}', 'test', 'planner_1', 'default', true);

INSERT INTO fx SELECT 'zone', zone_id FROM analysis_zone WHERE ward_code = 'TEST001';
INSERT INTO fx SELECT 'assessment', assessment_id FROM exposure_assessment WHERE zone_id = (SELECT v FROM fx WHERE k = 'zone');
INSERT INTO fx SELECT 'config', config_version FROM config_version WHERE scope = 'test' AND change_reason = 'default';

-- ---------------------------------------------------------------------
-- Scenario integrity (Section 6.2)
-- ---------------------------------------------------------------------
SELECT pg_temp.expect_error('Assessment scenario differs from its run',
  $q$INSERT INTO exposure_assessment (zone_id, run_id, scenario_code, total_population, coverage_status, is_synthetic)
     VALUES ((SELECT v FROM fx WHERE k = 'zone'), '00000000-0000-0000-0000-00000000000f', 'END', 1000, 'complete', true)$q$);

SELECT pg_temp.expect_error('Result scenario differs from its assessment',
  $q$INSERT INTO exposure_result VALUES ((SELECT v FROM fx WHERE k = 'assessment'),
     'ALL', 'Lden', 'WHO', 600, 40, 640, 360, 150, 160, true)$q$);

SELECT pg_temp.expect_error('Configuration calibrated on a WHO run',
  $q$INSERT INTO config_version (baseline_run_id, baseline_scenario_code, fixed_weights, scope, changed_by, change_reason, is_synthetic)
     VALUES ('00000000-0000-0000-0000-00000000000f', 'END', '{}', 'test', 'p', 'r', true)$q$);

SELECT pg_temp.expect_error('Configuration with half a baseline key',
  $q$INSERT INTO config_version (baseline_run_id, fixed_weights, scope, changed_by, change_reason, is_synthetic)
     VALUES ('00000000-0000-0000-0000-00000000000e', '{}', 'test', 'p', 'r', true)$q$);

SELECT pg_temp.expect_ok('Configuration calibrated on an END run',
  $q$INSERT INTO config_version (baseline_run_id, baseline_scenario_code, fixed_weights, scope, changed_by, change_reason, is_synthetic)
     VALUES ('00000000-0000-0000-0000-00000000000e', 'END', '{}', 'test', 'p', 'r', true)$q$);

-- ---------------------------------------------------------------------
-- Population accounting (BR-11)
-- ---------------------------------------------------------------------
SELECT pg_temp.expect_ok('Valid combined result: E 600, B 360, U 40 of 1,000',
  $q$INSERT INTO exposure_result VALUES ((SELECT v FROM fx WHERE k = 'assessment'),
     'ALL', 'Lden', 'END', 600, 40, 640, 360, 150, 160, true)$q$);

SELECT pg_temp.expect_error('E + B + U does not equal the ward total',
  $q$INSERT INTO exposure_result VALUES ((SELECT v FROM fx WHERE k = 'assessment'),
     'ALL', 'Lnight', 'END', 400, 50, 450, 500, 0, 0, true)$q$);

SELECT pg_temp.expect_error('Upper bound is not E + U',
  $q$INSERT INTO exposure_result VALUES ((SELECT v FROM fx WHERE k = 'assessment'),
     'ROAD', 'Lnight', 'END', 400, 50, 500, 550, NULL, NULL, true)$q$);

SELECT pg_temp.expect_error('Multiple-source counts on a single-source row',
  $q$INSERT INTO exposure_result VALUES ((SELECT v FROM fx WHERE k = 'assessment'),
     'ROAD', 'Lden', 'END', 500, 0, 500, 500, 10, 10, true)$q$);

SELECT pg_temp.expect_error('Multiple-source minimum above confirmed exposure',
  $q$INSERT INTO exposure_result VALUES ((SELECT v FROM fx WHERE k = 'assessment'),
     'ALL', 'Lnight', 'END', 400, 50, 450, 550, 420, 440, true)$q$);

-- ---------------------------------------------------------------------
-- Priority scores (BR-22, BR-24)
-- ---------------------------------------------------------------------
SELECT pg_temp.expect_error('Missing score without a reason',
  $q$INSERT INTO priority_assessment (assessment_id, config_version, result_mode, is_synthetic)
     VALUES ((SELECT v FROM fx WHERE k = 'assessment'), (SELECT v FROM fx WHERE k = 'config'), 'official', true)$q$);

SELECT pg_temp.expect_error('Score above 100',
  $q$INSERT INTO priority_assessment (assessment_id, config_version, result_mode, score, is_synthetic)
     VALUES ((SELECT v FROM fx WHERE k = 'assessment'), (SELECT v FROM fx WHERE k = 'config'), 'official', 120, true)$q$);

SELECT pg_temp.expect_error('Score without a configuration',
  $q$INSERT INTO priority_assessment (assessment_id, result_mode, score, is_synthetic)
     VALUES ((SELECT v FROM fx WHERE k = 'assessment'), 'official', 50, true)$q$);

SELECT pg_temp.expect_ok('Valid official score with lower-confidence label',
  $q$INSERT INTO priority_assessment (assessment_id, config_version, result_mode, score, lower_confidence, is_synthetic)
     VALUES ((SELECT v FROM fx WHERE k = 'assessment'), (SELECT v FROM fx WHERE k = 'config'), 'official', 54.75, true, true)$q$);

-- ---------------------------------------------------------------------
-- Proposals and decisions (BR-48 to BR-51, Section 6.2)
-- ---------------------------------------------------------------------
SELECT pg_temp.expect_ok('First proposal version',
  $q$INSERT INTO mitigation_proposal (priority_id, project_ref, version_number, source_type, indicator, intervention_type,
     estimated_cost, currency, reduction_db, submitted_by, status, is_synthetic, geom)
     VALUES ((SELECT max(priority_id) FROM priority_assessment WHERE assessment_id = (SELECT v FROM fx WHERE k = 'assessment')), 'P-1', 1, 'ROAD', 'Lden', 'noise_barrier',
     250000, 'GBP', 5, 'planner_1', 'Submitted', true, ST_Multi(ST_MakeEnvelope(0, 0, 100, 100, 27700)))$q$);

SELECT pg_temp.expect_error('Negative cost',
  $q$INSERT INTO mitigation_proposal (priority_id, project_ref, version_number, source_type, indicator, intervention_type,
     estimated_cost, currency, reduction_db, submitted_by, status, is_synthetic, geom)
     VALUES ((SELECT max(priority_id) FROM priority_assessment WHERE assessment_id = (SELECT v FROM fx WHERE k = 'assessment')), 'P-2', 1, 'ROAD', 'Lden', 'noise_barrier',
     -5, 'GBP', 5, 'planner_1', 'Submitted', true, ST_Multi(ST_MakeEnvelope(0, 0, 100, 100, 27700)))$q$);

SELECT pg_temp.expect_error('Revision of a proposal that was not returned for revision',
  $q$INSERT INTO mitigation_proposal (priority_id, project_ref, parent_proposal_id, version_number, source_type, indicator,
     intervention_type, estimated_cost, currency, reduction_db, submitted_by, status, is_synthetic, geom)
     VALUES ((SELECT max(priority_id) FROM priority_assessment WHERE assessment_id = (SELECT v FROM fx WHERE k = 'assessment')), 'P-1', (SELECT min(proposal_id) FROM mitigation_proposal WHERE project_ref = 'P-1'), 2,
     'ROAD', 'Lden', 'noise_barrier', 200000, 'GBP', 5, 'planner_1', 'Submitted', true,
     ST_Multi(ST_MakeEnvelope(0, 0, 100, 100, 27700)))$q$);

SELECT pg_temp.expect_error('Decision with two targets',
  $q$INSERT INTO decision (proposal_id, config_version, decision_maker_id, decision_type, justification, is_synthetic)
     VALUES ((SELECT min(proposal_id) FROM mitigation_proposal WHERE project_ref = 'P-1'), (SELECT v FROM fx WHERE k = 'config'), 'dm_1', 'approve', 'ok', true)$q$);

SELECT pg_temp.expect_error('Decision without a target',
  $q$INSERT INTO decision (decision_maker_id, decision_type, justification, is_synthetic)
     VALUES ('dm_1', 'approve', 'ok', true)$q$);

SELECT pg_temp.expect_error('Planner approves their own proposal',
  $q$INSERT INTO decision (proposal_id, decision_maker_id, decision_type, justification, is_synthetic)
     VALUES ((SELECT min(proposal_id) FROM mitigation_proposal WHERE project_ref = 'P-1'), 'planner_1', 'approve', 'ok', true)$q$);

SELECT pg_temp.expect_error('Publication without a public justification',
  $q$INSERT INTO decision (proposal_id, decision_maker_id, decision_type, justification, is_published, is_synthetic)
     VALUES ((SELECT min(proposal_id) FROM mitigation_proposal WHERE project_ref = 'P-1'), 'dm_1', 'approve', 'ok', true, true)$q$);

SELECT pg_temp.expect_ok('Independent revision request',
  $q$INSERT INTO decision (proposal_id, decision_maker_id, decision_type, justification, is_synthetic)
     VALUES ((SELECT min(proposal_id) FROM mitigation_proposal WHERE project_ref = 'P-1'), 'dm_1', 'request_revision', 'add cost detail', true)$q$);

SELECT pg_temp.expect_error('Second decision on the same proposal version',
  $q$INSERT INTO decision (proposal_id, decision_maker_id, decision_type, justification, is_synthetic)
     VALUES ((SELECT min(proposal_id) FROM mitigation_proposal WHERE project_ref = 'P-1'), 'dm_2', 'approve', 'ok', true)$q$);

SELECT pg_temp.expect_ok('Revision after a revision request',
  $q$UPDATE mitigation_proposal SET status = 'Revision Requested' WHERE proposal_id = (SELECT min(proposal_id) FROM mitigation_proposal WHERE project_ref = 'P-1');
     INSERT INTO mitigation_proposal (priority_id, project_ref, parent_proposal_id, version_number, source_type, indicator,
     intervention_type, estimated_cost, currency, reduction_db, submitted_by, status, is_synthetic, geom)
     VALUES ((SELECT max(priority_id) FROM priority_assessment WHERE assessment_id = (SELECT v FROM fx WHERE k = 'assessment')), 'P-1', (SELECT min(proposal_id) FROM mitigation_proposal WHERE project_ref = 'P-1'), 2,
     'ROAD', 'Lden', 'noise_barrier', 200000, 'GBP', 5, 'planner_1', 'Submitted', true,
     ST_Multi(ST_MakeEnvelope(0, 0, 100, 100, 27700)))$q$);

SELECT pg_temp.expect_error('Planner approves their own weight change',
  $q$INSERT INTO decision (config_version, decision_maker_id, decision_type, justification, is_synthetic)
     VALUES ((SELECT v FROM fx WHERE k = 'config'), 'planner_1', 'approve', 'ok', true)$q$);

-- ---------------------------------------------------------------------
-- Complaints (BR-26 to BR-28, BR-74)
-- ---------------------------------------------------------------------
SELECT pg_temp.expect_ok('Verified complaint',
  $q$INSERT INTO citizen_complaint (zone_id, source_type, occurred_at, submitted_at, duration_min, verified,
     event_token_hash, tracking_code_hash, status, is_synthetic, geom)
     VALUES ((SELECT v FROM fx WHERE k = 'zone'), 'AIRCRAFT', '2026-12-01 02:10+00', '2026-12-01 08:00+00', 20, true,
     'evt-1', 'trk-1', 'Submitted', true, ST_SetSRID(ST_MakePoint(500, 500), 27700))$q$);

SELECT pg_temp.expect_error('Unverified complaint',
  $q$INSERT INTO citizen_complaint (zone_id, source_type, occurred_at, submitted_at, duration_min, verified,
     event_token_hash, tracking_code_hash, status, is_synthetic, geom)
     VALUES ((SELECT v FROM fx WHERE k = 'zone'), 'ROAD', now(), now(), 10, false, 'evt-2', 'trk-2', 'Submitted', true,
     ST_SetSRID(ST_MakePoint(500, 500), 27700))$q$);

SELECT pg_temp.expect_error('Duplicate report of the same event by the same person',
  $q$INSERT INTO citizen_complaint (zone_id, source_type, occurred_at, submitted_at, duration_min, verified,
     event_token_hash, tracking_code_hash, status, is_synthetic, geom)
     VALUES ((SELECT v FROM fx WHERE k = 'zone'), 'AIRCRAFT', now(), now(), 10, true, 'evt-1', 'trk-3', 'Submitted', true,
     ST_SetSRID(ST_MakePoint(500, 500), 27700))$q$);

SELECT pg_temp.expect_error('Closed complaint without an outcome',
  $q$INSERT INTO citizen_complaint (zone_id, source_type, occurred_at, submitted_at, duration_min, verified,
     event_token_hash, tracking_code_hash, status, closed_at, is_synthetic, geom)
     VALUES ((SELECT v FROM fx WHERE k = 'zone'), 'ROAD', now(), now(), 10, true, 'evt-4', 'trk-4', 'Closed', now(), true,
     ST_SetSRID(ST_MakePoint(500, 500), 27700))$q$);

-- ---------------------------------------------------------------------
-- Report
-- ---------------------------------------------------------------------
SELECT n AS "#", test, expected, outcome FROM test_log ORDER BY n;
SELECT count(*) FILTER (WHERE outcome LIKE 'PASS%') AS passed,
       count(*) FILTER (WHERE outcome LIKE 'FAIL%') AS failed
FROM test_log;

ROLLBACK;
