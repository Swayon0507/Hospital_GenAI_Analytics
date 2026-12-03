# Data-quality results

Run `20261202T224603.764463` on data source **cms**.

**53 checks: 50 passed, 0 errors, 3 warnings.**

| Check | Category | Description | Severity | Expected | Observed | Result |
|---|---|---|---|---|---|---|
| `COMP_general_info_ccn` | completeness | staging.general_info: Facility ID is never missing | error | 0 | 0 | PASS |
| `COMP_hrrp_ccn` | completeness | staging.hrrp: Facility ID is never missing | error | 0 | 0 | PASS |
| `COMP_complications_deaths_ccn` | completeness | staging.complications_deaths: Facility ID is never missing | error | 0 | 0 | PASS |
| `COMP_hcahps_ccn` | completeness | staging.hcahps: Facility ID is never missing | error | 0 | 0 | PASS |
| `COMP_mspb_ccn` | completeness | staging.mspb: Facility ID is never missing | error | 0 | 0 | PASS |
| `COMP_hrrp_measure` | completeness | staging.hrrp: measure ID is never missing | error | 0 | 0 | PASS |
| `COMP_complications_deaths_measure` | completeness | staging.complications_deaths: measure ID is never missing | error | 0 | 0 | PASS |
| `COMP_hcahps_measure` | completeness | staging.hcahps: measure ID is never missing | error | 0 | 0 | PASS |
| `COMP_mspb_measure` | completeness | staging.mspb: measure ID is never missing | error | 0 | 0 | PASS |
| `COMP_hrrp_err_reported` | completeness | Share of HRRP rows with a numeric excess readmission ratio (CMS suppresses small hospitals) | warning | >= 50% | 63.9% | PASS |
| `COMP_outcome_comparison_coverage` | completeness | Outcome measures for which CMS published no 'compared to national' result for any hospital | warning | 0 | 8 | WARN |
| `COMP_star_rating_coverage` | completeness | Share of hospitals with a CMS overall star rating | warning | >= 50% | 58.3% | PASS |
| `UNIQ_general_info_ccn` | uniqueness | Hospital General Information has one row per CCN | error | 0 | 0 | PASS |
| `UNIQ_hrrp_grain` | uniqueness | staging.hrrp has one row per CCN x measure | error | 0 | 0 | PASS |
| `UNIQ_complications_deaths_grain` | uniqueness | staging.complications_deaths has one row per CCN x measure | error | 0 | 0 | PASS |
| `UNIQ_hcahps_grain` | uniqueness | staging.hcahps has one row per CCN x measure | error | 0 | 0 | PASS |
| `UNIQ_mspb_grain` | uniqueness | staging.mspb has one row per CCN x measure | error | 0 | 0 | PASS |
| `VALID_general_info_ccn_format` | validity | staging.general_info: every CCN is 6 letters/digits after padding | error | 0 | 0 | PASS |
| `VALID_hrrp_ccn_format` | validity | staging.hrrp: every CCN is 6 letters/digits after padding | error | 0 | 0 | PASS |
| `VALID_complications_deaths_ccn_format` | validity | staging.complications_deaths: every CCN is 6 letters/digits after padding | error | 0 | 0 | PASS |
| `VALID_hcahps_ccn_format` | validity | staging.hcahps: every CCN is 6 letters/digits after padding | error | 0 | 0 | PASS |
| `VALID_mspb_ccn_format` | validity | staging.mspb: every CCN is 6 letters/digits after padding | error | 0 | 0 | PASS |
| `VALID_err_range` | validity | Excess readmission ratio is between 0.5 and 2.0 | warning | 0 | 1 | WARN |
| `VALID_readm_rates_range` | validity | Predicted and expected readmission rates are 0-100% | error | 0 | 0 | PASS |
| `VALID_err_text_codes` | validity | Non-numeric values in Excess Readmission Ratio are only known CMS codes | warning | 0 | 0 | PASS |
| `VALID_overall_rating_codes` | validity | Hospital overall rating is 1-5 or a known CMS code | error | 0 | 0 | PASS |
| `VALID_hcahps_star_codes` | validity | HCAHPS star rating is 1-5 or a known CMS code | error | 0 | 0 | PASS |
| `VALID_hcahps_percent_range` | validity | HCAHPS answer percent is 0-100 | error | 0 | 0 | PASS |
| `VALID_mortality_range` | validity | Mortality and hip/knee scores are 0-100% | error | 0 | 0 | PASS |
| `VALID_mspb_range` | validity | MSPB ratio is between 0.3 and 3.0 | warning | 0 | 0 | PASS |
| `VALID_state_codes` | validity | Every hospital state is a known US state or territory | error | 0 | 0 | PASS |
| `CONS_err_equals_pred_over_exp` | consistency | Excess readmission ratio = predicted / expected rate (within 0.5%) | warning | 0 | 0 | PASS |
| `CONS_ci_brackets_score` | consistency | Lower estimate <= score <= higher estimate for outcome measures | warning | 0 | 0 | PASS |
| `CONS_period_assigned` | consistency | Every fact row has a measurement period | warning | 0 | 0 | PASS |
| `REF_fact_readmission_hospital` | referential | dw.fact_readmission: no orphan hospital keys | error | 0 | 0 | PASS |
| `REF_fact_readmission_measure` | referential | dw.fact_readmission: no orphan measure IDs | error | 0 | 0 | PASS |
| `REF_fact_outcome_hospital` | referential | dw.fact_outcome: no orphan hospital keys | error | 0 | 0 | PASS |
| `REF_fact_outcome_measure` | referential | dw.fact_outcome: no orphan measure IDs | error | 0 | 0 | PASS |
| `REF_fact_patient_experience_hospital` | referential | dw.fact_patient_experience: no orphan hospital keys | error | 0 | 0 | PASS |
| `REF_fact_patient_experience_measure` | referential | dw.fact_patient_experience: no orphan measure IDs | error | 0 | 0 | PASS |
| `REF_fact_spending_hospital` | referential | dw.fact_spending: no orphan hospital keys | error | 0 | 0 | PASS |
| `REF_fact_spending_measure` | referential | dw.fact_spending: no orphan measure IDs | error | 0 | 0 | PASS |
| `REF_fact_ccn_not_in_general_info` | referential | Hospitals in measure files but missing from General Information (kept, flagged) | warning | 0 | 37 | WARN |
| `RECON_general_info_staging_rows` | reconciliation | staging.general_info row count equals the source CSV row count | error | 0 | 0 | PASS |
| `RECON_hrrp_staging_rows` | reconciliation | staging.hrrp row count equals the source CSV row count | error | 0 | 0 | PASS |
| `RECON_complications_deaths_staging_rows` | reconciliation | staging.complications_deaths row count equals the source CSV row count | error | 0 | 0 | PASS |
| `RECON_hcahps_staging_rows` | reconciliation | staging.hcahps row count equals the source CSV row count | error | 0 | 0 | PASS |
| `RECON_mspb_staging_rows` | reconciliation | staging.mspb row count equals the source CSV row count | error | 0 | 0 | PASS |
| `RECON_fact_readmission_rows` | reconciliation | dw.fact_readmission keeps every distinct CCN x measure row from staging.hrrp | error | 0 | 0 | PASS |
| `RECON_fact_outcome_rows` | reconciliation | dw.fact_outcome keeps every distinct CCN x measure row from staging.complications_deaths | error | 0 | 0 | PASS |
| `RECON_fact_patient_experience_rows` | reconciliation | dw.fact_patient_experience keeps every distinct CCN x measure row from staging.hcahps | error | 0 | 0 | PASS |
| `RECON_fact_spending_rows` | reconciliation | dw.fact_spending keeps every distinct CCN x measure row from staging.mspb | error | 0 | 0 | PASS |
| `RECON_dim_hospital_rows` | reconciliation | dw.dim_hospital has every distinct CCN in General Information | error | 0 | 0 | PASS |
