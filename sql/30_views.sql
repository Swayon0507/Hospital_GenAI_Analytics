-- Flattened views for Power BI and the assistant. Each view is safe to read
-- without joins, and its grain is stated in its comment.

CREATE OR REPLACE VIEW bi.v_readmissions AS
SELECT h.ccn, h.hospital_name, h.state_code, s.state_name, s.region, h.hospital_type, h.ownership_group,
       f.condition_code, c.condition_name, f.number_of_discharges, f.excess_readmission_ratio,
       f.predicted_readmission_rate, f.expected_readmission_rate, f.number_of_readmissions,
       f.readmissions_too_few, f.is_excess, p.label AS measurement_period
FROM dw.fact_readmission f
JOIN dw.dim_hospital h USING (hospital_key)
JOIN dw.dim_condition c USING (condition_code)
LEFT JOIN dw.dim_state s ON s.state_code = h.state_code
LEFT JOIN dw.dim_period p USING (period_key);
COMMENT ON VIEW bi.v_readmissions IS 'Grain: hospital x HRRP condition. Excess readmission ratios with hospital attributes.';

CREATE OR REPLACE VIEW bi.v_outcomes AS
SELECT h.ccn, h.hospital_name, h.state_code, s.state_name, s.region, h.hospital_type, h.ownership_group,
       f.measure_id, m.measure_name, m.measure_family, f.condition_code, f.score, f.lower_estimate,
       f.higher_estimate, f.denominator, f.compared_to_national, m.unit, p.label AS measurement_period
FROM dw.fact_outcome f
JOIN dw.dim_hospital h USING (hospital_key)
JOIN dw.dim_measure m USING (measure_id)
LEFT JOIN dw.dim_state s ON s.state_code = h.state_code
LEFT JOIN dw.dim_period p USING (period_key);
COMMENT ON VIEW bi.v_outcomes IS 'Grain: hospital x outcome measure (mortality, patient safety, hip/knee complications). Lower score is better.';

CREATE OR REPLACE VIEW bi.v_patient_experience AS
SELECT h.ccn, h.hospital_name, h.state_code, s.state_name, s.region, h.hospital_type, h.ownership_group,
       f.measure_id, m.measure_name, f.star_rating, f.answer_percent, f.linear_mean_value,
       f.completed_surveys, f.response_rate_pct, p.label AS measurement_period
FROM dw.fact_patient_experience f
JOIN dw.dim_hospital h USING (hospital_key)
JOIN dw.dim_measure m USING (measure_id)
LEFT JOIN dw.dim_state s ON s.state_code = h.state_code
LEFT JOIN dw.dim_period p USING (period_key);
COMMENT ON VIEW bi.v_patient_experience IS 'Grain: hospital x HCAHPS measure. Higher is better.';

CREATE OR REPLACE VIEW bi.v_hospital_scorecard AS
WITH readm AS (
    SELECT hospital_key,
           round(avg(excess_readmission_ratio), 4)                 AS avg_excess_readmission_ratio,
           count(excess_readmission_ratio)                          AS readmission_conditions_reported,
           count(*) FILTER (WHERE is_excess)                        AS readmission_conditions_excess,
           (array_agg(condition_code ORDER BY excess_readmission_ratio DESC NULLS LAST))[1] AS worst_readmission_condition,
           max(excess_readmission_ratio)                            AS worst_excess_readmission_ratio
    FROM dw.fact_readmission GROUP BY hospital_key
), outc AS (
    SELECT hospital_key,
           count(*) FILTER (WHERE measure_id LIKE 'MORT%' AND compared_to_national = 'Worse')  AS mortality_measures_worse,
           count(*) FILTER (WHERE measure_id LIKE 'MORT%' AND compared_to_national = 'Better') AS mortality_measures_better,
           count(*) FILTER (WHERE measure_id LIKE 'PSI%' AND compared_to_national = 'Worse')   AS safety_measures_worse,
           max(score) FILTER (WHERE measure_id = 'MORT_30_HF')                                AS hf_death_rate,
           max(score) FILTER (WHERE measure_id = 'MORT_30_PN')                                AS pn_death_rate,
           max(score) FILTER (WHERE measure_id = 'PSI_90')                                    AS psi_90_score
    FROM dw.fact_outcome GROUP BY hospital_key
), pe AS (
    SELECT hospital_key,
           max(star_rating)    FILTER (WHERE measure_id = 'H_STAR_RATING')     AS hcahps_summary_star,
           max(answer_percent) FILTER (WHERE measure_id = 'H_HSP_RATING_9_10') AS pct_rating_9_or_10,
           max(answer_percent) FILTER (WHERE measure_id = 'H_RECMND_DY')       AS pct_definitely_recommend,
           max(completed_surveys)                                             AS completed_surveys
    FROM dw.fact_patient_experience GROUP BY hospital_key
)
SELECT h.ccn, h.hospital_name, h.city, h.state_code, s.state_name, s.region, h.hospital_type, h.ownership,
       h.ownership_group, h.emergency_services, h.overall_star_rating,
       r.avg_excess_readmission_ratio, r.readmission_conditions_reported, r.readmission_conditions_excess,
       r.worst_readmission_condition, r.worst_excess_readmission_ratio,
       o.mortality_measures_worse, o.mortality_measures_better, o.safety_measures_worse,
       o.hf_death_rate, o.pn_death_rate, o.psi_90_score,
       pe.hcahps_summary_star, pe.pct_rating_9_or_10, pe.pct_definitely_recommend, pe.completed_surveys,
       sp.mspb_ratio, h.in_general_info
FROM dw.dim_hospital h
LEFT JOIN dw.dim_state s ON s.state_code = h.state_code
LEFT JOIN readm r USING (hospital_key)
LEFT JOIN outc  o USING (hospital_key)
LEFT JOIN pe      USING (hospital_key)
LEFT JOIN dw.fact_spending sp ON sp.hospital_key = h.hospital_key AND sp.measure_id = 'MSPB-1';
COMMENT ON VIEW bi.v_hospital_scorecard IS 'Grain: one row per hospital. Overall star rating, readmission summary, 30-day death rates (hf_death_rate, pn_death_rate, percent), PSI 90, patient safety measures worse than national, HCAHPS summary star, MSPB ratio. mortality_measures_worse/better are 0 when CMS publishes no mortality comparison (see DATA COVERAGE). Best starting point for hospital-level questions.';

CREATE OR REPLACE VIEW bi.v_state_summary AS
SELECT s.state_code, s.state_name, s.region,
       count(*)                                         AS hospitals,
       round(avg(sc.overall_star_rating), 2)            AS avg_overall_star_rating,
       round(avg(sc.avg_excess_readmission_ratio), 4)   AS avg_excess_readmission_ratio,
       sum(sc.readmission_conditions_excess)            AS hospital_conditions_with_excess_readmissions,
       sum(sc.readmission_conditions_reported)          AS hospital_conditions_reported,
       round(100.0 * sum(sc.readmission_conditions_excess) / nullif(sum(sc.readmission_conditions_reported), 0), 1)
                                                        AS pct_conditions_with_excess_readmissions,
       round(avg(sc.hcahps_summary_star), 2)            AS avg_hcahps_summary_star,
       round(avg(sc.mspb_ratio), 3)                     AS avg_mspb_ratio,
       round(avg(sc.hf_death_rate), 2)                  AS avg_hf_death_rate,
       sum(sc.safety_measures_worse)                    AS safety_measures_worse,
       sum(sc.mortality_measures_worse)                 AS mortality_measures_worse
FROM bi.v_hospital_scorecard sc
JOIN dw.dim_state s USING (state_code)
GROUP BY s.state_code, s.state_name, s.region;
COMMENT ON VIEW bi.v_state_summary IS 'Grain: one row per state. Averages are simple (unweighted) means across hospitals with data.';

CREATE OR REPLACE VIEW bi.v_condition_summary AS
SELECT c.condition_code, c.condition_name,
       count(f.excess_readmission_ratio)                AS hospitals_reported,
       round(avg(f.excess_readmission_ratio), 4)        AS avg_excess_readmission_ratio,
       count(*) FILTER (WHERE f.is_excess)              AS hospitals_with_excess,
       round(100.0 * count(*) FILTER (WHERE f.is_excess) / nullif(count(f.excess_readmission_ratio), 0), 1)
                                                        AS pct_hospitals_with_excess,
       round(avg(f.predicted_readmission_rate), 2)      AS avg_predicted_readmission_rate
FROM dw.dim_condition c
JOIN dw.fact_readmission f USING (condition_code)
GROUP BY c.condition_code, c.condition_name;
COMMENT ON VIEW bi.v_condition_summary IS 'Grain: one row per HRRP condition, across all hospitals that reported it.';
