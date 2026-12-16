-- =====================================================================
-- GMT 352 · Transport noise exposure assessment and mitigation priorities
-- Week 3 · Relational schema (PostgreSQL 16 + PostGIS 3)
--
-- Implements the 12 entities of Section 6 of docs/GMT352_Weeks_1_and_2.md.
-- Table names are snake_case versions of the entity names:
--   AnalysisZone -> analysis_zone, PopulationGrid -> population_grid, ...
-- All geometries use British National Grid (EPSG:27700).
-- =====================================================================

CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pgcrypto;          -- gen_random_uuid()

DROP SCHEMA IF EXISTS noise CASCADE;
CREATE SCHEMA noise;
SET search_path = noise, public;

-- ---------------------------------------------------------------------
-- Shared value lists
-- ---------------------------------------------------------------------
CREATE DOMAIN source_code    AS text CHECK (VALUE IN ('ROAD', 'RAIL', 'AIRCRAFT'));
CREATE DOMAIN indicator_code AS text CHECK (VALUE IN ('Lden', 'Lnight', 'Lday', 'Levening'));
CREATE DOMAIN scenario       AS text CHECK (VALUE IN ('WHO', 'END'));
CREATE DOMAIN people         AS numeric CHECK (VALUE >= 0);

-- =====================================================================
-- 1. Spatial base layers
-- =====================================================================

-- 1. AnalysisZone: one ward (or synthetic test zone) per boundary version
CREATE TABLE analysis_zone (
    zone_id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ward_code        text     NOT NULL,
    ward_name        text     NOT NULL,
    borough_name     text     NOT NULL,
    boundary_year    smallint NOT NULL CHECK (boundary_year BETWEEN 1990 AND 2100),
    dataset_key      text     NOT NULL,
    provider         text     NOT NULL,
    dataset_version  text     NOT NULL,
    reference_year   smallint NOT NULL,
    licence          text     NOT NULL,
    is_synthetic     boolean  NOT NULL,
    geom             geometry(MultiPolygon, 27700) NOT NULL CHECK (ST_IsValid(geom)),
    UNIQUE (ward_code, boundary_year)
);

-- 2. PopulationGrid: original population cells (Census 2021 output areas in the pilot)
CREATE TABLE population_grid (
    grid_id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    cell_code        text     NOT NULL,              -- e.g. OA21CD, kept for traceability
    population       people   NOT NULL,
    population_type  text     NOT NULL CHECK (population_type IN ('residential', 'workday')),
    resolution_m     numeric  CHECK (resolution_m > 0), -- null for irregular cells such as output areas
    dataset_key      text     NOT NULL,
    provider         text     NOT NULL,
    dataset_version  text     NOT NULL,
    reference_year   smallint NOT NULL,
    licence          text     NOT NULL,
    is_synthetic     boolean  NOT NULL,
    geom             geometry(MultiPolygon, 27700) NOT NULL CHECK (ST_IsValid(geom)),
    UNIQUE (dataset_key, population_type, cell_code)
);

-- 3. NoisePolygon: noise bands derived from the original rasters
CREATE TABLE noise_polygon (
    polygon_id       bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_type      source_code    NOT NULL,
    indicator        indicator_code NOT NULL,
    db_lower         numeric NOT NULL,                -- inclusive
    db_upper         numeric,                         -- exclusive; null = open top band
    resolution_m     numeric CHECK (resolution_m > 0),
    dataset_key      text     NOT NULL,
    provider         text     NOT NULL,
    dataset_version  text     NOT NULL,
    reference_year   smallint NOT NULL,
    licence          text     NOT NULL,
    is_synthetic     boolean  NOT NULL,
    geom             geometry(MultiPolygon, 27700) NOT NULL CHECK (ST_IsValid(geom)),
    CHECK (db_upper IS NULL OR db_upper > db_lower)
);

-- 4. SensitiveFacility: one representative point per school, hospital or nursing home
CREATE TABLE sensitive_facility (
    facility_id      bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    zone_id          bigint NOT NULL REFERENCES analysis_zone (zone_id),
    facility_name    text,
    facility_type    text   NOT NULL CHECK (facility_type IN ('school', 'hospital', 'nursing_home', 'other')),
    operating_period text   CHECK (operating_period IN ('day', 'night', 'day_and_night')),
    dataset_key      text     NOT NULL,
    provider         text     NOT NULL,
    dataset_version  text     NOT NULL,
    reference_year   smallint NOT NULL,
    licence          text     NOT NULL,
    is_synthetic     boolean  NOT NULL,
    geom             geometry(Point, 27700) NOT NULL
);

-- 5. CitizenComplaint: verified reports, private tracking and shared investigations
CREATE TABLE citizen_complaint (
    complaint_id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    zone_id                 bigint NOT NULL REFERENCES analysis_zone (zone_id),
    source_type             source_code NOT NULL,
    occurred_at             timestamptz NOT NULL,
    submitted_at            timestamptz NOT NULL,
    duration_min            numeric NOT NULL CHECK (duration_min > 0),
    description             text,
    verified                boolean NOT NULL CHECK (verified),      -- BR-26: no case without verification
    event_token_hash        text    NOT NULL UNIQUE,                 -- duplicate control (BR-28)
    tracking_code_hash      text    NOT NULL UNIQUE,                 -- private status lookup
    status                  text    NOT NULL CHECK (status IN ('Submitted', 'Under Review',
                                'Awaiting Field Investigation', 'Under Investigation', 'Closed', 'Rejected')),
    reviewed_by             text,
    investigation_group_id  bigint REFERENCES citizen_complaint (complaint_id),
    review_details          jsonb,
    investigation           jsonb,                                   -- held only by the lead complaint
    resolution_type         text CHECK (resolution_type IN ('Confirmed', 'Unconfirmed', 'Referred',
                                'Existing Assessment', 'Data Update Required')),
    outcome_summary         text,
    closed_at               timestamptz,
    is_synthetic            boolean NOT NULL,
    geom                    geometry(Point, 27700) NOT NULL,
    CHECK (submitted_at >= occurred_at),
    CHECK ((status IN ('Closed', 'Rejected')) = (closed_at IS NOT NULL)),
    CHECK (status <> 'Closed'   OR resolution_type IS NOT NULL),     -- BR-74
    CHECK (status <> 'Rejected' OR outcome_summary IS NOT NULL),     -- rejection needs a reason
    CHECK (investigation IS NULL OR investigation_group_id = complaint_id)  -- only the lead holds findings
);

-- =====================================================================
-- 2. Runs and configuration
-- =====================================================================

-- 6. AnalysisRun: one calculation with its inputs and screening scenario
CREATE TABLE analysis_run (
    run_id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    scenario_code       scenario NOT NULL,
    reference_year      smallint NOT NULL,
    study_area          text     NOT NULL,
    boundary_year       smallint NOT NULL,
    population_type     text     NOT NULL CHECK (population_type IN ('residential', 'workday')),
    thresholds          jsonb    NOT NULL,
    input_versions      jsonb    NOT NULL,
    processing_version  text     NOT NULL,
    created_at          timestamptz NOT NULL DEFAULT now(),
    is_synthetic        boolean  NOT NULL,
    UNIQUE (run_id, scenario_code)
);

-- 7. ConfigVersion: fixed weights and frozen scaling references
CREATE TABLE config_version (
    config_version          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    parent_version          bigint REFERENCES config_version (config_version),
    baseline_run_id         uuid,
    baseline_scenario_code  text CHECK (baseline_scenario_code IS NULL OR baseline_scenario_code = 'END'),
    fixed_weights           jsonb NOT NULL,
    scaling_references      jsonb,
    classification_settings jsonb,
    scope                   text NOT NULL,
    evidence                jsonb,
    changed_by              text NOT NULL,
    change_reason           text NOT NULL,
    submitted_at            timestamptz NOT NULL DEFAULT now(),
    is_synthetic            boolean NOT NULL,
    FOREIGN KEY (baseline_run_id, baseline_scenario_code)
        REFERENCES analysis_run (run_id, scenario_code) MATCH FULL,
    CHECK (parent_version IS NULL OR parent_version <> config_version)
);

-- =====================================================================
-- 3. Exposure results
-- =====================================================================

-- 8. ExposureAssessment: one ward within one run
CREATE TABLE exposure_assessment (
    assessment_id       bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    zone_id             bigint   NOT NULL REFERENCES analysis_zone (zone_id),
    run_id              uuid     NOT NULL,
    scenario_code       scenario NOT NULL,
    total_population    people,                       -- null when the population is unknown
    affected_facilities integer  CHECK (affected_facilities >= 0),
    severity_details    jsonb,
    facility_details    jsonb,
    coverage_status     text     NOT NULL CHECK (coverage_status IN ('complete', 'partial', 'unavailable')),
    assessed_at         timestamptz NOT NULL DEFAULT now(),
    is_synthetic        boolean  NOT NULL,
    UNIQUE (zone_id, run_id),
    UNIQUE (assessment_id, scenario_code),
    FOREIGN KEY (run_id, scenario_code) REFERENCES analysis_run (run_id, scenario_code)
);

-- 9. ExposureResult: E, B and U populations by source and indicator
CREATE TABLE exposure_result (
    assessment_id    bigint         NOT NULL,
    source_type      text           NOT NULL CHECK (source_type IN ('ROAD', 'RAIL', 'AIRCRAFT', 'ALL')),
    indicator        indicator_code NOT NULL,
    scenario_code    scenario       NOT NULL,
    exposed_min_pop  people NOT NULL,                 -- E
    unknown_pop      people NOT NULL,                 -- U
    exposed_max_pop  people NOT NULL,                 -- E + U
    below_pop        people NOT NULL,                 -- B
    multi_min_pop    people,                          -- ALL rows only
    multi_max_pop    people,
    is_synthetic     boolean NOT NULL,
    PRIMARY KEY (assessment_id, source_type, indicator, scenario_code),
    FOREIGN KEY (assessment_id, scenario_code)
        REFERENCES exposure_assessment (assessment_id, scenario_code) ON DELETE CASCADE,
    -- BR-11 within the row (small tolerance for numeric allocation)
    CHECK (abs(exposed_max_pop - (exposed_min_pop + unknown_pop)) < 0.001),
    CHECK (exposed_min_pop <= exposed_max_pop),
    CHECK (source_type = 'ALL' OR (multi_min_pop IS NULL AND multi_max_pop IS NULL)),
    CHECK (source_type <> 'ALL' OR (multi_min_pop IS NOT NULL AND multi_max_pop IS NOT NULL)),
    CHECK (multi_min_pop IS NULL OR
           (multi_min_pop <= multi_max_pop AND multi_max_pop <= exposed_max_pop + 0.001
            AND multi_min_pop <= exposed_min_pop + 0.001))
);

-- BR-11 across tables: E + B + U equals the ward total
CREATE FUNCTION check_population_total() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE t numeric;
BEGIN
    SELECT total_population INTO t FROM exposure_assessment WHERE assessment_id = NEW.assessment_id;
    IF t IS NOT NULL AND abs(NEW.exposed_min_pop + NEW.below_pop + NEW.unknown_pop - t) > 0.5 THEN
        RAISE EXCEPTION 'BR-11: E + B + U (%) differs from ward total (%) for assessment %',
            NEW.exposed_min_pop + NEW.below_pop + NEW.unknown_pop, t, NEW.assessment_id;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER exposure_result_total BEFORE INSERT OR UPDATE ON exposure_result
    FOR EACH ROW EXECUTE FUNCTION check_population_total();

-- =====================================================================
-- 4. Priorities, proposals and decisions
-- =====================================================================

-- 10. PriorityAssessment: official and sensitivity scores
CREATE TABLE priority_assessment (
    priority_id       bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    assessment_id     bigint NOT NULL REFERENCES exposure_assessment (assessment_id),
    config_version    bigint REFERENCES config_version (config_version),
    criterion_values  jsonb,
    weights           jsonb,
    contributions     jsonb,
    result_mode       text NOT NULL CHECK (result_mode = 'official' OR result_mode LIKE 'sensitivity:%'),
    score             numeric CHECK (score BETWEEN 0 AND 100),
    priority_level    text CHECK (priority_level IN ('First review', 'Second review', 'Routine review', 'Unclassified')),
    lower_confidence  boolean,                      -- U share above 5% for Lden or Lnight (BR-24)
    extreme_flag      text CHECK (extreme_flag IN ('yes', 'no', 'unknown')),
    exclusion_reason  text,
    calculated_at     timestamptz NOT NULL DEFAULT now(),
    is_synthetic      boolean NOT NULL,
    CHECK ((score IS NULL) = (exclusion_reason IS NOT NULL)),   -- a missing score always has a reason
    CHECK (config_version IS NOT NULL OR score IS NULL),         -- only excluded rows may lack a configuration
    UNIQUE (assessment_id, config_version, result_mode)
);
CREATE UNIQUE INDEX priority_excluded_once ON priority_assessment (assessment_id, result_mode)
    WHERE config_version IS NULL;

-- 11. MitigationProposal: intervention versions and their benefits
CREATE TABLE mitigation_proposal (
    proposal_id                bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    priority_id                bigint NOT NULL REFERENCES priority_assessment (priority_id),
    project_ref                text   NOT NULL,
    parent_proposal_id         bigint REFERENCES mitigation_proposal (proposal_id),
    version_number             integer NOT NULL CHECK (version_number >= 1),
    source_type                source_code    NOT NULL,
    indicator                  indicator_code NOT NULL,
    intervention_type          text NOT NULL CHECK (intervention_type IN
                                   ('noise_barrier', 'speed_restriction', 'low_noise_surface', 'traffic_management')),
    estimated_cost             numeric NOT NULL CHECK (estimated_cost >= 0),
    currency                   char(3) NOT NULL,
    reduction_db               numeric NOT NULL CHECK (reduction_db >= 0),
    reduced_pop                people,
    reduced_3db_pop            people,
    definite_benefit_pop       people,
    possible_benefit_pop       people,
    person_db_reduction        numeric CHECK (person_db_reduction >= 0),
    remaining_exposed_min_pop  people,
    remaining_exposed_max_pop  people,
    scenario_details           jsonb,
    submitted_by               text NOT NULL,
    submitted_at               timestamptz NOT NULL DEFAULT now(),
    status                     text NOT NULL CHECK (status IN ('Submitted', 'Revision Requested', 'Approved', 'Rejected')),
    is_outdated                boolean NOT NULL DEFAULT false,
    is_synthetic               boolean NOT NULL,
    geom                       geometry(MultiPolygon, 27700) NOT NULL CHECK (ST_IsValid(geom)),
    CHECK (parent_proposal_id IS NULL OR parent_proposal_id <> proposal_id),
    CHECK ((parent_proposal_id IS NULL) = (version_number = 1)),
    CHECK (reduced_3db_pop IS NULL OR reduced_pop IS NULL OR reduced_3db_pop <= reduced_pop),
    CHECK (remaining_exposed_min_pop IS NULL OR remaining_exposed_max_pop IS NULL
           OR remaining_exposed_min_pop <= remaining_exposed_max_pop)
);

-- A revision keeps its project and baseline and has a higher version number,
-- which also rules out cycles (BR-50, Section 6.2).
CREATE FUNCTION check_proposal_revision() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE p mitigation_proposal%ROWTYPE;
BEGIN
    IF NEW.parent_proposal_id IS NULL THEN RETURN NEW; END IF;
    SELECT * INTO p FROM mitigation_proposal WHERE proposal_id = NEW.parent_proposal_id;
    IF NEW.version_number <> p.version_number + 1 THEN
        RAISE EXCEPTION 'A revision must follow its parent version (parent %, new %)', p.version_number, NEW.version_number;
    END IF;
    IF NEW.project_ref <> p.project_ref OR NEW.priority_id <> p.priority_id THEN
        RAISE EXCEPTION 'A revision must keep the project reference and baseline priority assessment';
    END IF;
    IF p.status <> 'Revision Requested' THEN
        RAISE EXCEPTION 'Only a proposal returned for revision can be resubmitted (parent status: %)', p.status;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER mitigation_proposal_revision BEFORE INSERT OR UPDATE ON mitigation_proposal
    FOR EACH ROW EXECUTE FUNCTION check_proposal_revision();

-- 12. Decision: one independent review of exactly one proposal or configuration
CREATE TABLE decision (
    decision_id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    proposal_id           bigint REFERENCES mitigation_proposal (proposal_id),
    config_version        bigint REFERENCES config_version (config_version),
    decision_maker_id     text NOT NULL,
    decision_type         text NOT NULL CHECK (decision_type IN ('approve', 'reject', 'request_revision')),
    justification         text NOT NULL,
    public_justification  text,
    is_published          boolean NOT NULL DEFAULT false,
    decided_at            timestamptz NOT NULL DEFAULT now(),
    is_synthetic          boolean NOT NULL,
    UNIQUE (proposal_id),
    UNIQUE (config_version),
    CHECK ((proposal_id IS NULL) <> (config_version IS NULL)),                       -- exactly one target
    CHECK (decision_type <> 'request_revision' OR proposal_id IS NOT NULL),
    CHECK (NOT is_published OR (proposal_id IS NOT NULL AND decision_type IN ('approve', 'reject')
                                AND public_justification IS NOT NULL))
);

-- Independent review: nobody decides on their own submission (BR-48, BR-62)
CREATE FUNCTION check_decision_independence() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE author text;
BEGIN
    IF NEW.proposal_id IS NOT NULL THEN
        SELECT submitted_by INTO author FROM mitigation_proposal WHERE proposal_id = NEW.proposal_id;
    ELSE
        SELECT changed_by INTO author FROM config_version WHERE config_version = NEW.config_version;
    END IF;
    IF author = NEW.decision_maker_id THEN
        RAISE EXCEPTION 'BR-48/BR-62: % cannot review their own submission', author;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER decision_independence BEFORE INSERT OR UPDATE ON decision
    FOR EACH ROW EXECUTE FUNCTION check_decision_independence();

-- =====================================================================
-- Indexes
-- =====================================================================
CREATE INDEX analysis_zone_geom      ON analysis_zone      USING gist (geom);
CREATE INDEX population_grid_geom    ON population_grid    USING gist (geom);
CREATE INDEX noise_polygon_geom      ON noise_polygon      USING gist (geom);
CREATE INDEX noise_polygon_lookup    ON noise_polygon      (source_type, indicator, db_lower);
CREATE INDEX sensitive_facility_geom ON sensitive_facility USING gist (geom);
CREATE INDEX citizen_complaint_geom  ON citizen_complaint  USING gist (geom);
CREATE INDEX citizen_complaint_group ON citizen_complaint  (investigation_group_id);
CREATE INDEX mitigation_proposal_geom ON mitigation_proposal USING gist (geom);
CREATE INDEX exposure_assessment_run ON exposure_assessment (run_id);
