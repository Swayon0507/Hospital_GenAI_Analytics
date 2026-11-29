-- Fact tables. Grain is stated on each table. DISTINCT ON protects the primary
-- keys if CMS ever ships a duplicate row; the duplicate is still reported by the
-- data-quality checks, which run against staging.

-- ---------------------------------------------------------------- fact_readmission
CREATE TABLE dw.fact_readmission (
    hospital_key               integer NOT NULL REFERENCES dw.dim_hospital,
    measure_id                 text    NOT NULL REFERENCES dw.dim_measure,
    condition_code             text    NOT NULL REFERENCES dw.dim_condition,
    period_key                 integer REFERENCES dw.dim_period,
    number_of_discharges       integer,
    excess_readmission_ratio   numeric(8,4),
    predicted_readmission_rate numeric(8,4),
    expected_readmission_rate  numeric(8,4),
    number_of_readmissions     integer,
    readmissions_too_few       boolean NOT NULL,
    footnote                   text,
    is_excess                  boolean,
    PRIMARY KEY (hospital_key, measure_id)
);

INSERT INTO dw.fact_readmission
SELECT DISTINCT ON (h.hospital_key, s.measure_name)
    h.hospital_key, s.measure_name, m.condition_code, p.period_key,
    dw.to_int(s.number_of_discharges),
    dw.to_num(s.excess_readmission_ratio),
    dw.to_num(s.predicted_readmission_rate),
    dw.to_num(s.expected_readmission_rate),
    dw.to_int(s.number_of_readmissions),
    coalesce(s.number_of_readmissions ILIKE 'Too Few%', false),
    s.footnote,
    CASE WHEN dw.to_num(s.excess_readmission_ratio) IS NULL THEN NULL
         ELSE dw.to_num(s.excess_readmission_ratio) > 1 END
FROM staging.hrrp s
JOIN dw.dim_hospital h ON h.ccn = dw.norm_ccn(s.facility_id)
JOIN dw.dim_measure  m ON m.measure_id = s.measure_name
LEFT JOIN dw.dim_period p ON p.start_date = dw.to_date_us(s.start_date) AND p.end_date = dw.to_date_us(s.end_date)
ORDER BY h.hospital_key, s.measure_name;

COMMENT ON TABLE  dw.fact_readmission IS 'Grain: hospital x HRRP condition. Source: CMS Hospital Readmissions Reduction Program FY 2026.';
COMMENT ON COLUMN dw.fact_readmission.excess_readmission_ratio IS 'Predicted / expected 30-day readmission rate. Above 1 = more readmissions than expected for a similar hospital. NULL when CMS does not report it (too few cases).';
COMMENT ON COLUMN dw.fact_readmission.is_excess IS 'true when excess_readmission_ratio > 1. These conditions count toward the HRRP payment reduction.';
COMMENT ON COLUMN dw.fact_readmission.readmissions_too_few IS 'true when CMS suppressed the readmission count as "Too Few to Report".';

-- ---------------------------------------------------------------- fact_outcome
CREATE TABLE dw.fact_outcome (
    hospital_key         integer NOT NULL REFERENCES dw.dim_hospital,
    measure_id           text    NOT NULL REFERENCES dw.dim_measure,
    condition_code       text    REFERENCES dw.dim_condition,
    period_key           integer REFERENCES dw.dim_period,
    compared_to_national text    NOT NULL,
    denominator          integer,
    score                numeric(10,4),
    lower_estimate       numeric(10,4),
    higher_estimate      numeric(10,4),
    footnote             text,
    PRIMARY KEY (hospital_key, measure_id)
);

INSERT INTO dw.fact_outcome
SELECT DISTINCT ON (h.hospital_key, s.measure_id)
    h.hospital_key, s.measure_id, m.condition_code, p.period_key,
    CASE WHEN s.compared_to_national ILIKE 'Better%'       THEN 'Better'
         WHEN s.compared_to_national ILIKE 'Worse%'        THEN 'Worse'
         WHEN s.compared_to_national ILIKE 'No Different%' THEN 'No Different'
         WHEN s.compared_to_national ILIKE '%Too Small%'   THEN 'Too Few Cases'
         ELSE 'Not Available' END,
    dw.to_int(s.denominator), dw.to_num(s.score), dw.to_num(s.lower_estimate), dw.to_num(s.higher_estimate),
    s.footnote
FROM staging.complications_deaths s
JOIN dw.dim_hospital h ON h.ccn = dw.norm_ccn(s.facility_id)
JOIN dw.dim_measure  m ON m.measure_id = s.measure_id
LEFT JOIN dw.dim_period p ON p.start_date = dw.to_date_us(s.start_date) AND p.end_date = dw.to_date_us(s.end_date)
ORDER BY h.hospital_key, s.measure_id;

COMMENT ON TABLE  dw.fact_outcome IS 'Grain: hospital x measure. 30-day death rates (MORT_30_*), patient safety indicators (PSI_*), hip/knee complication rate (COMP_HIP_KNEE). Lower scores are better. Source: CMS Complications and Deaths - Hospital.';
COMMENT ON COLUMN dw.fact_outcome.compared_to_national IS 'Better, No Different, Worse (than national), Too Few Cases, Not Available.';
COMMENT ON COLUMN dw.fact_outcome.score IS 'Mortality and hip/knee: percent. PSI_03-PSI_15: rate per 1,000 eligible discharges. PSI_90: composite ratio.';

-- ---------------------------------------------------------------- fact_patient_experience
CREATE TABLE dw.fact_patient_experience (
    hospital_key      integer NOT NULL REFERENCES dw.dim_hospital,
    measure_id        text    NOT NULL REFERENCES dw.dim_measure,
    period_key        integer REFERENCES dw.dim_period,
    star_rating       smallint CHECK (star_rating BETWEEN 1 AND 5),
    answer_percent    numeric(5,1) CHECK (answer_percent BETWEEN 0 AND 100),
    linear_mean_value numeric(5,1),
    completed_surveys integer,
    response_rate_pct numeric(5,1),
    footnote          text,
    PRIMARY KEY (hospital_key, measure_id)
);

INSERT INTO dw.fact_patient_experience
SELECT DISTINCT ON (h.hospital_key, s.hcahps_measure_id)
    h.hospital_key, s.hcahps_measure_id, p.period_key,
    CASE WHEN dw.to_int(s.patient_survey_star_rating) BETWEEN 1 AND 5 THEN dw.to_int(s.patient_survey_star_rating) END,
    CASE WHEN dw.to_num(s.hcahps_answer_percent) BETWEEN 0 AND 100 THEN dw.to_num(s.hcahps_answer_percent) END,
    dw.to_num(s.hcahps_linear_mean_value),
    dw.to_int(s.number_of_completed_surveys),
    dw.to_num(s.survey_response_rate_percent),
    nullif(concat_ws(';', s.patient_survey_star_rating_footnote, s.hcahps_answer_percent_footnote), '')
FROM staging.hcahps s
JOIN dw.dim_hospital h ON h.ccn = dw.norm_ccn(s.facility_id)
JOIN dw.dim_measure  m ON m.measure_id = s.hcahps_measure_id
LEFT JOIN dw.dim_period p ON p.start_date = dw.to_date_us(s.start_date) AND p.end_date = dw.to_date_us(s.end_date)
ORDER BY h.hospital_key, s.hcahps_measure_id;

COMMENT ON TABLE  dw.fact_patient_experience IS 'Grain: hospital x HCAHPS measure. H_STAR_RATING is the HCAHPS summary star rating. *_STAR_RATING rows fill star_rating; percent rows (e.g. H_HSP_RATING_9_10, H_RECMND_DY) fill answer_percent. Source: CMS Patient survey (HCAHPS) - Hospital.';

-- ---------------------------------------------------------------- fact_spending
CREATE TABLE dw.fact_spending (
    hospital_key integer NOT NULL REFERENCES dw.dim_hospital,
    measure_id   text    NOT NULL REFERENCES dw.dim_measure,
    period_key   integer REFERENCES dw.dim_period,
    mspb_ratio   numeric(6,2),
    footnote     text,
    PRIMARY KEY (hospital_key, measure_id)
);

INSERT INTO dw.fact_spending
SELECT DISTINCT ON (h.hospital_key, s.measure_id)
    h.hospital_key, s.measure_id, p.period_key, dw.to_num(s.score), s.footnote
FROM staging.mspb s
JOIN dw.dim_hospital h ON h.ccn = dw.norm_ccn(s.facility_id)
JOIN dw.dim_measure  m ON m.measure_id = s.measure_id
LEFT JOIN dw.dim_period p ON p.start_date = dw.to_date_us(s.start_date) AND p.end_date = dw.to_date_us(s.end_date)
ORDER BY h.hospital_key, s.measure_id;

COMMENT ON TABLE  dw.fact_spending IS 'Grain: hospital x spending measure (MSPB-1). Source: CMS Medicare Spending Per Beneficiary - Hospital.';
COMMENT ON COLUMN dw.fact_spending.mspb_ratio IS 'Hospital MSPB amount / national median MSPB amount. 1.00 = national median; below 1 = Medicare spends less per episode than at the median hospital.';
