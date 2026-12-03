# Data-quality test plan

## Purpose
The assistant and the dashboard are only as trustworthy as the warehouse under them. This plan defines the
automated checks that run after every load, what each one expects, and what happens when one fails.

## How the checks run
- `python -m hpa.pipeline all` loads staging, builds the warehouse and runs every check.
- Each check is one SQL query returning a number, compared with an expected rule (`src/hpa/dq/checks.py`).
- Results are stored in `audit.dq_results` (one row per check per run) and written to `reports/dq_report.md`.
- **Severity.** An *error* stops the pipeline with a non-zero exit code, so a broken load never reaches
  the assistant or Power BI. A *warning* is reported and investigated, but it is expected in real CMS data
  (for example suppressed values).

## Check categories

| Category | What it protects against |
|---|---|
| Completeness | Missing hospital IDs or measure IDs; too few reported values to analyse |
| Uniqueness | Duplicate rows that would double-count hospitals in averages |
| Validity | Values outside their possible range; unknown text codes mixed into numeric columns |
| Consistency | Values that contradict each other (ratio ≠ predicted / expected; score outside its interval) |
| Referential integrity | Broken joins: fact rows with no matching hospital or measure (orphan keys) |
| Reconciliation | Rows lost or gained between the source CSV, staging and the warehouse |

## The checks (53)

| Check ID | Category | Description | Expected | Severity |
|---|---|---|---|---|
| `COMP_general_info_ccn` | completeness | staging.general_info: Facility ID is never missing | 0 | error |
| `COMP_hrrp_ccn` | completeness | staging.hrrp: Facility ID is never missing | 0 | error |
| `COMP_complications_deaths_ccn` | completeness | staging.complications_deaths: Facility ID is never missing | 0 | error |
| `COMP_hcahps_ccn` | completeness | staging.hcahps: Facility ID is never missing | 0 | error |
| `COMP_mspb_ccn` | completeness | staging.mspb: Facility ID is never missing | 0 | error |
| `COMP_hrrp_measure` | completeness | staging.hrrp: measure ID is never missing | 0 | error |
| `COMP_complications_deaths_measure` | completeness | staging.complications_deaths: measure ID is never missing | 0 | error |
| `COMP_hcahps_measure` | completeness | staging.hcahps: measure ID is never missing | 0 | error |
| `COMP_mspb_measure` | completeness | staging.mspb: measure ID is never missing | 0 | error |
| `COMP_hrrp_err_reported` | completeness | Share of HRRP rows with a numeric excess readmission ratio (CMS suppresses small hospitals) | >= 50% | warning |
| `COMP_outcome_comparison_coverage` | completeness | Outcome measures for which CMS published no 'compared to national' result for any hospital | 0 | warning |
| `COMP_star_rating_coverage` | completeness | Share of hospitals with a CMS overall star rating | >= 50% | warning |
| `UNIQ_general_info_ccn` | uniqueness | Hospital General Information has one row per CCN | 0 | error |
| `UNIQ_hrrp_grain` | uniqueness | staging.hrrp has one row per CCN x measure | 0 | error |
| `UNIQ_complications_deaths_grain` | uniqueness | staging.complications_deaths has one row per CCN x measure | 0 | error |
| `UNIQ_hcahps_grain` | uniqueness | staging.hcahps has one row per CCN x measure | 0 | error |
| `UNIQ_mspb_grain` | uniqueness | staging.mspb has one row per CCN x measure | 0 | error |
| `VALID_general_info_ccn_format` | validity | staging.general_info: every CCN is 6 letters/digits after padding | 0 | error |
| `VALID_hrrp_ccn_format` | validity | staging.hrrp: every CCN is 6 letters/digits after padding | 0 | error |
| `VALID_complications_deaths_ccn_format` | validity | staging.complications_deaths: every CCN is 6 letters/digits after padding | 0 | error |
| `VALID_hcahps_ccn_format` | validity | staging.hcahps: every CCN is 6 letters/digits after padding | 0 | error |
| `VALID_mspb_ccn_format` | validity | staging.mspb: every CCN is 6 letters/digits after padding | 0 | error |
| `VALID_err_range` | validity | Excess readmission ratio is between 0.5 and 2.0 | 0 | warning |
| `VALID_readm_rates_range` | validity | Predicted and expected readmission rates are 0-100% | 0 | error |
| `VALID_err_text_codes` | validity | Non-numeric values in Excess Readmission Ratio are only known CMS codes | 0 | warning |
| `VALID_overall_rating_codes` | validity | Hospital overall rating is 1-5 or a known CMS code | 0 | error |
| `VALID_hcahps_star_codes` | validity | HCAHPS star rating is 1-5 or a known CMS code | 0 | error |
| `VALID_hcahps_percent_range` | validity | HCAHPS answer percent is 0-100 | 0 | error |
| `VALID_mortality_range` | validity | Mortality and hip/knee scores are 0-100% | 0 | error |
| `VALID_mspb_range` | validity | MSPB ratio is between 0.3 and 3.0 | 0 | warning |
| `VALID_state_codes` | validity | Every hospital state is a known US state or territory | 0 | error |
| `CONS_err_equals_pred_over_exp` | consistency | Excess readmission ratio = predicted / expected rate (within 0.5%) | 0 | warning |
| `CONS_ci_brackets_score` | consistency | Lower estimate <= score <= higher estimate for outcome measures | 0 | warning |
| `CONS_period_assigned` | consistency | Every fact row has a measurement period | 0 | warning |
| `REF_fact_readmission_hospital` | referential | dw.fact_readmission: no orphan hospital keys | 0 | error |
| `REF_fact_readmission_measure` | referential | dw.fact_readmission: no orphan measure IDs | 0 | error |
| `REF_fact_outcome_hospital` | referential | dw.fact_outcome: no orphan hospital keys | 0 | error |
| `REF_fact_outcome_measure` | referential | dw.fact_outcome: no orphan measure IDs | 0 | error |
| `REF_fact_patient_experience_hospital` | referential | dw.fact_patient_experience: no orphan hospital keys | 0 | error |
| `REF_fact_patient_experience_measure` | referential | dw.fact_patient_experience: no orphan measure IDs | 0 | error |
| `REF_fact_spending_hospital` | referential | dw.fact_spending: no orphan hospital keys | 0 | error |
| `REF_fact_spending_measure` | referential | dw.fact_spending: no orphan measure IDs | 0 | error |
| `REF_fact_ccn_not_in_general_info` | referential | Hospitals in measure files but missing from General Information (kept, flagged) | 0 | warning |
| `RECON_general_info_staging_rows` | reconciliation | staging.general_info row count equals the source CSV row count | 0 | error |
| `RECON_hrrp_staging_rows` | reconciliation | staging.hrrp row count equals the source CSV row count | 0 | error |
| `RECON_complications_deaths_staging_rows` | reconciliation | staging.complications_deaths row count equals the source CSV row count | 0 | error |
| `RECON_hcahps_staging_rows` | reconciliation | staging.hcahps row count equals the source CSV row count | 0 | error |
| `RECON_mspb_staging_rows` | reconciliation | staging.mspb row count equals the source CSV row count | 0 | error |
| `RECON_fact_readmission_rows` | reconciliation | dw.fact_readmission keeps every distinct CCN x measure row from staging.hrrp | 0 | error |
| `RECON_fact_outcome_rows` | reconciliation | dw.fact_outcome keeps every distinct CCN x measure row from staging.complications_deaths | 0 | error |
| `RECON_fact_patient_experience_rows` | reconciliation | dw.fact_patient_experience keeps every distinct CCN x measure row from staging.hcahps | 0 | error |
| `RECON_fact_spending_rows` | reconciliation | dw.fact_spending keeps every distinct CCN x measure row from staging.mspb | 0 | error |
| `RECON_dim_hospital_rows` | reconciliation | dw.dim_hospital has every distinct CCN in General Information | 0 | error |

## Tests of the tests
A check that never fails proves nothing, so `tests/test_data_quality.py` plants one defect at a time in staging
and asserts that the matching check catches it:

| Planted defect | Check that must fail |
|---|---|
| A duplicated HRRP row | `UNIQ_hrrp_grain`, `RECON_hrrp_staging_rows` |
| An HCAHPS answer percent of 150 | `VALID_hcahps_percent_range` |
| An overall rating of "Five" | `VALID_overall_rating_codes` |
| A missing Facility ID in MSPB | `COMP_mspb_ccn` |
| Two hospitals in HRRP but not General Information (built into the fixtures) | `REF_fact_ccn_not_in_general_info` (warning, count 2) |

The same file checks the parsing rules: "Not Available" and "Too Few to Report" become NULL (never 0),
`1,204` parses as 1204, and CCN `10001` is padded to `010001`.

## Cleaning rules (applied in SQL)

| Issue in CMS files | Rule |
|---|---|
| Text codes in numeric columns ("Not Available", "N/A", "Too Few to Report", "Not Applicable") | Converted to NULL by `dw.to_num` / `dw.to_int`; excluded from averages |
| CCN leading zeros dropped by spreadsheets | Padded to 6 characters by `dw.norm_ccn` |
| Dates as MM/DD/YYYY text | Parsed by `dw.to_date_us` into `dw.dim_period` |
| Hospital in a measure file but not in General Information | Kept in `dim_hospital` with `in_general_info = false`, reported as a warning |
| Duplicate rows | One row kept per grain (DISTINCT ON); duplicate still reported as an error |
| Long "Compared to National" labels | Shortened to Better / No Different / Worse / Too Few Cases / Not Available |

## Results
- Latest run: `reports/dq_report.md`.
- On the synthetic fixtures: all checks pass except the planted orphan warning.
- **Coverage gap found in the real data (added Dec 2, 2026).** The CMS release loaded on Nov 29, 2026 has *no*
  "compared to national" result for any hospital on the 30-day mortality measures or hip/knee complications, although
  the rates themselves are present (for example, 3,040 hospitals have a heart failure death rate). None of the original
  52 checks caught this, because every value was a valid CMS code. Check `COMP_outcome_comparison_coverage` was added
  to catch it. As a result, two evaluation questions that asked for "worse than national" mortality had a gold answer
  of 0, and were replaced (q08, q26); the views, insights and dashboard use death rates and patient safety comparisons
  instead, and the assistant is told which measures lack comparisons.
- **To do after loading real CMS data:** paste the summary line from `reports/dq_report.md` here, and explain every
  warning (for example, the share of suppressed ratios, and any hospitals missing from General Information).
