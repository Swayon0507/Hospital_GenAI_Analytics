-- Dimension tables. Rebuilt from scratch on every run (idempotent).
DROP VIEW IF EXISTS bi.v_hospital_scorecard, bi.v_readmissions, bi.v_outcomes, bi.v_patient_experience,
    bi.v_state_summary, bi.v_condition_summary CASCADE;
DROP TABLE IF EXISTS dw.fact_readmission, dw.fact_outcome, dw.fact_patient_experience, dw.fact_spending CASCADE;
DROP TABLE IF EXISTS dw.dim_hospital, dw.dim_measure, dw.dim_condition, dw.dim_period, dw.dim_state CASCADE;

-- ---------------------------------------------------------------- dim_state
CREATE TABLE dw.dim_state (
    state_code  char(2) PRIMARY KEY,
    state_name  text    NOT NULL,
    region      text    NOT NULL
);
INSERT INTO dw.dim_state VALUES
 ('CT','Connecticut','Northeast'),('ME','Maine','Northeast'),('MA','Massachusetts','Northeast'),
 ('NH','New Hampshire','Northeast'),('RI','Rhode Island','Northeast'),('VT','Vermont','Northeast'),
 ('NJ','New Jersey','Northeast'),('NY','New York','Northeast'),('PA','Pennsylvania','Northeast'),
 ('IL','Illinois','Midwest'),('IN','Indiana','Midwest'),('MI','Michigan','Midwest'),('OH','Ohio','Midwest'),
 ('WI','Wisconsin','Midwest'),('IA','Iowa','Midwest'),('KS','Kansas','Midwest'),('MN','Minnesota','Midwest'),
 ('MO','Missouri','Midwest'),('NE','Nebraska','Midwest'),('ND','North Dakota','Midwest'),('SD','South Dakota','Midwest'),
 ('DE','Delaware','South'),('FL','Florida','South'),('GA','Georgia','South'),('MD','Maryland','South'),
 ('NC','North Carolina','South'),('SC','South Carolina','South'),('VA','Virginia','South'),
 ('DC','District of Columbia','South'),('WV','West Virginia','South'),('AL','Alabama','South'),
 ('KY','Kentucky','South'),('MS','Mississippi','South'),('TN','Tennessee','South'),('AR','Arkansas','South'),
 ('LA','Louisiana','South'),('OK','Oklahoma','South'),('TX','Texas','South'),
 ('AZ','Arizona','West'),('CO','Colorado','West'),('ID','Idaho','West'),('MT','Montana','West'),
 ('NV','Nevada','West'),('NM','New Mexico','West'),('UT','Utah','West'),('WY','Wyoming','West'),
 ('AK','Alaska','West'),('CA','California','West'),('HI','Hawaii','West'),('OR','Oregon','West'),
 ('WA','Washington','West'),
 ('PR','Puerto Rico','Territory'),('GU','Guam','Territory'),('VI','U.S. Virgin Islands','Territory'),
 ('AS','American Samoa','Territory'),('MP','Northern Mariana Islands','Territory');
COMMENT ON TABLE dw.dim_state IS 'US states, DC and territories with Census region.';

-- ---------------------------------------------------------------- dim_condition
CREATE TABLE dw.dim_condition (
    condition_code text PRIMARY KEY,
    condition_name text NOT NULL,
    in_hrrp        boolean NOT NULL
);
INSERT INTO dw.dim_condition VALUES
 ('AMI','Heart attack (acute myocardial infarction)', true),
 ('HF','Heart failure', true),
 ('PN','Pneumonia', true),
 ('COPD','Chronic obstructive pulmonary disease (COPD)', true),
 ('HIP_KNEE','Elective hip/knee replacement', true),
 ('CABG','Coronary artery bypass graft (CABG) surgery', true),
 ('STK','Stroke', false);
COMMENT ON TABLE dw.dim_condition IS 'Clinical conditions. in_hrrp = one of the six conditions in the Hospital Readmissions Reduction Program.';

-- ---------------------------------------------------------------- dim_hospital
CREATE TABLE dw.dim_hospital (
    hospital_key          serial PRIMARY KEY,
    ccn                   text UNIQUE NOT NULL,
    hospital_name         text NOT NULL,
    address               text,
    city                  text,
    state_code            char(2) REFERENCES dw.dim_state,
    zip_code              text,
    county                text,
    phone                 text,
    hospital_type         text,
    ownership             text,
    ownership_group       text,
    emergency_services    boolean,
    birthing_friendly     boolean,
    overall_star_rating   smallint CHECK (overall_star_rating BETWEEN 1 AND 5),
    overall_rating_footnote text,
    mort_measures_worse   integer,
    safety_measures_worse integer,
    readm_measures_worse  integer,
    in_general_info       boolean NOT NULL
);

INSERT INTO dw.dim_hospital (ccn, hospital_name, address, city, state_code, zip_code, county, phone,
    hospital_type, ownership, ownership_group, emergency_services, birthing_friendly, overall_star_rating,
    overall_rating_footnote, mort_measures_worse, safety_measures_worse, readm_measures_worse, in_general_info)
SELECT DISTINCT ON (dw.norm_ccn(facility_id))
    dw.norm_ccn(facility_id),
    initcap(facility_name),
    address, initcap(city_town), upper(state), zip_code, initcap(county_parish), telephone_number,
    hospital_type, hospital_ownership,
    CASE
        WHEN hospital_ownership ILIKE 'Voluntary non-profit%' THEN 'Non-profit'
        WHEN hospital_ownership ILIKE 'Proprietary%'          THEN 'For-profit'
        WHEN hospital_ownership ILIKE 'Government%'           THEN 'Government'
        WHEN hospital_ownership ILIKE '%Veterans%'            THEN 'Veterans Health Administration'
        WHEN hospital_ownership ILIKE '%Department of Defense%' THEN 'Department of Defense'
        WHEN hospital_ownership ILIKE 'Physician%'            THEN 'Physician-owned'
        WHEN hospital_ownership ILIKE 'Tribal%'               THEN 'Tribal'
        ELSE 'Other'
    END,
    CASE upper(emergency_services) WHEN 'YES' THEN true WHEN 'NO' THEN false END,
    upper(coalesce(meets_criteria_for_birthing_friendly_designation, '')) = 'Y',
    CASE WHEN dw.to_int(hospital_overall_rating) BETWEEN 1 AND 5 THEN dw.to_int(hospital_overall_rating) END,
    hospital_overall_rating_footnote,
    dw.to_int(count_of_mort_measures_worse),
    dw.to_int(count_of_safety_measures_worse),
    dw.to_int(count_of_readm_measures_worse),
    true
FROM staging.general_info
WHERE facility_id IS NOT NULL
ORDER BY dw.norm_ccn(facility_id);

-- Hospitals that appear in a fact file but not in General Information are kept,
-- with the name and state that file provides, and flagged in_general_info = false.
INSERT INTO dw.dim_hospital (ccn, hospital_name, state_code, in_general_info)
SELECT DISTINCT ON (ccn) ccn, initcap(name), upper(state), false
FROM (
    SELECT dw.norm_ccn(facility_id) AS ccn, facility_name AS name, state FROM staging.hrrp
    UNION ALL SELECT dw.norm_ccn(facility_id), facility_name, state FROM staging.complications_deaths
    UNION ALL SELECT dw.norm_ccn(facility_id), facility_name, state FROM staging.hcahps
    UNION ALL SELECT dw.norm_ccn(facility_id), facility_name, state FROM staging.mspb
) s
WHERE ccn IS NOT NULL AND ccn NOT IN (SELECT ccn FROM dw.dim_hospital)
ORDER BY ccn, name;

CREATE INDEX ON dw.dim_hospital (state_code);

COMMENT ON TABLE  dw.dim_hospital IS 'One row per hospital (CMS Certification Number). Source: CMS Hospital General Information.';
COMMENT ON COLUMN dw.dim_hospital.ccn IS 'CMS Certification Number, 6 characters, the hospital ID shared by all CMS files.';
COMMENT ON COLUMN dw.dim_hospital.hospital_type IS 'e.g. Acute Care Hospitals, Critical Access Hospitals, Childrens, Acute Care - Veterans Administration.';
COMMENT ON COLUMN dw.dim_hospital.ownership_group IS 'Simplified ownership: Non-profit, For-profit, Government, Veterans Health Administration, Department of Defense, Physician-owned, Tribal, Other.';
COMMENT ON COLUMN dw.dim_hospital.overall_star_rating IS 'CMS Overall Hospital Quality Star Rating, 1 (worst) to 5 (best). NULL when CMS does not rate the hospital.';
COMMENT ON COLUMN dw.dim_hospital.mort_measures_worse IS 'Number of the hospital''s mortality measures that CMS rates worse than the national rate.';
COMMENT ON COLUMN dw.dim_hospital.in_general_info IS 'false = hospital appears in a measure file but not in Hospital General Information.';

-- ---------------------------------------------------------------- dim_measure
CREATE TABLE dw.dim_measure (
    measure_id       text PRIMARY KEY,
    measure_name     text NOT NULL,
    measure_family   text NOT NULL,
    condition_code   text REFERENCES dw.dim_condition,
    source_dataset   text NOT NULL,
    higher_is_better boolean,
    unit             text
);

INSERT INTO dw.dim_measure
SELECT DISTINCT
    measure_name,
    'Excess readmission ratio: ' || c.condition_name,
    'READMISSION',
    c.condition_code,
    'hrrp', false, 'ratio (predicted / expected)'
FROM staging.hrrp h
JOIN dw.dim_condition c ON c.condition_code = replace(substring(h.measure_name FROM 'READM-30-(.*)-HRRP'), '-', '_');

INSERT INTO dw.dim_measure
SELECT DISTINCT ON (measure_id)
    measure_id, measure_name,
    CASE WHEN measure_id LIKE 'PSI%' THEN 'PATIENT_SAFETY'
         WHEN measure_id LIKE 'MORT%' OR measure_name ILIKE '%mortality%' OR measure_name ILIKE '%death%'
              THEN 'MORTALITY'
         ELSE 'COMPLICATION' END,
    CASE WHEN measure_id LIKE 'MORT_30_%' THEN substring(measure_id FROM 9)
         WHEN measure_id = 'COMP_HIP_KNEE' THEN 'HIP_KNEE' END,
    'complications_deaths', false,
    CASE WHEN measure_id LIKE 'MORT%' OR measure_id = 'COMP_HIP_KNEE' THEN 'percent'
         WHEN measure_id = 'PSI_90' THEN 'composite ratio'
         WHEN measure_id LIKE 'PSI%' THEN 'rate per 1,000 eligible discharges'
         ELSE 'see measure name and the CMS data dictionary' END
FROM staging.complications_deaths
WHERE measure_id IS NOT NULL
ORDER BY measure_id;

INSERT INTO dw.dim_measure
SELECT DISTINCT ON (hcahps_measure_id)
    hcahps_measure_id, hcahps_question, 'PATIENT_EXPERIENCE', NULL, 'hcahps', true,
    CASE WHEN hcahps_measure_id LIKE '%STAR_RATING' THEN 'stars (1-5)'
         WHEN hcahps_measure_id LIKE '%LINEAR_SCORE' THEN 'linear mean score (0-100)'
         ELSE 'percent of patients' END
FROM staging.hcahps
WHERE hcahps_measure_id IS NOT NULL
ORDER BY hcahps_measure_id;

INSERT INTO dw.dim_measure
SELECT DISTINCT ON (measure_id)
    measure_id, measure_name, 'SPENDING', NULL, 'mspb', false, 'ratio to national median'
FROM staging.mspb
WHERE measure_id IS NOT NULL
ORDER BY measure_id;

COMMENT ON TABLE dw.dim_measure IS 'Every measure in the warehouse. measure_family: READMISSION, MORTALITY, PATIENT_SAFETY, COMPLICATION, PATIENT_EXPERIENCE, SPENDING. higher_is_better tells which direction is good.';

-- ---------------------------------------------------------------- dim_period
CREATE TABLE dw.dim_period (
    period_key  serial PRIMARY KEY,
    start_date  date NOT NULL,
    end_date    date NOT NULL,
    label       text NOT NULL,
    UNIQUE (start_date, end_date)
);
INSERT INTO dw.dim_period (start_date, end_date, label)
SELECT s, e, to_char(s, 'Mon YYYY') || ' - ' || to_char(e, 'Mon YYYY')
FROM (
    SELECT dw.to_date_us(start_date) s, dw.to_date_us(end_date) e FROM staging.hrrp
    UNION SELECT dw.to_date_us(start_date), dw.to_date_us(end_date) FROM staging.complications_deaths
    UNION SELECT dw.to_date_us(start_date), dw.to_date_us(end_date) FROM staging.hcahps
    UNION SELECT dw.to_date_us(start_date), dw.to_date_us(end_date) FROM staging.mspb
) p
WHERE s IS NOT NULL AND e IS NOT NULL
ORDER BY s, e;
COMMENT ON TABLE dw.dim_period IS 'Measurement periods (start and end dates) that CMS reports each measure over.';
