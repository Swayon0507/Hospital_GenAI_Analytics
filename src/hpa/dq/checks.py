"""Automated data-quality checks.

Each check is one SQL query that returns a single number, plus the rule that
number must satisfy. Results are stored in audit.dq_results and written to
reports/dq_report.md. Errors fail the pipeline; warnings are reported.

Check ID prefixes: COMP completeness, UNIQ uniqueness, VALID validity,
CONS consistency, REF referential integrity, RECON reconciliation.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import Callable

from sqlalchemy import text
from sqlalchemy.engine import Engine

from .. import config

KNOWN_CODES = ("'Not Available'", "'N/A'", "'Too Few to Report'", "'Not Applicable'")


@dataclass
class Check:
    check_id: str
    category: str
    description: str
    sql: str
    expected: str
    rule: Callable[[float], bool]
    severity: str = "error"


@dataclass
class Result:
    check_id: str
    category: str
    description: str
    severity: str
    expected: str
    observed: str
    passed: bool


def eq0() -> tuple[str, Callable]:
    return "0", lambda v: v == 0


def checks() -> list[Check]:
    c: list[Check] = []
    stg = {"general_info": None, "hrrp": "measure_name", "complications_deaths": "measure_id",
           "hcahps": "hcahps_measure_id", "mspb": "measure_id"}

    # ---------------- completeness
    for t in stg:
        c.append(Check(f"COMP_{t}_ccn", "completeness", f"staging.{t}: Facility ID is never missing",
                       f"SELECT count(*) FROM staging.{t} WHERE facility_id IS NULL", *eq0()))
    for t, col in stg.items():
        if col:
            c.append(Check(f"COMP_{t}_measure", "completeness", f"staging.{t}: measure ID is never missing",
                           f"SELECT count(*) FROM staging.{t} WHERE {col} IS NULL", *eq0()))
    c.append(Check("COMP_hrrp_err_reported", "completeness",
                   "Share of HRRP rows with a numeric excess readmission ratio (CMS suppresses small hospitals)",
                   "SELECT round(100.0 * count(excess_readmission_ratio) / count(*), 1) FROM dw.fact_readmission",
                   ">= 50%", lambda v: v >= 50, "warning"))
    c.append(Check("COMP_outcome_comparison_coverage", "completeness",
                   "Outcome measures for which CMS published no 'compared to national' result for any hospital",
                   "SELECT count(*) FROM (SELECT measure_id FROM dw.fact_outcome GROUP BY 1 HAVING "
                   "count(*) FILTER (WHERE compared_to_national <> 'Not Available') = 0) m",
                   *eq0(), "warning"))
    c.append(Check("COMP_star_rating_coverage", "completeness",
                   "Share of hospitals with a CMS overall star rating",
                   "SELECT round(100.0 * count(overall_star_rating) / count(*), 1) FROM dw.dim_hospital WHERE in_general_info",
                   ">= 50%", lambda v: v >= 50, "warning"))

    # ---------------- uniqueness
    c.append(Check("UNIQ_general_info_ccn", "uniqueness", "Hospital General Information has one row per CCN",
                   "SELECT count(*) FROM (SELECT dw.norm_ccn(facility_id) FROM staging.general_info "
                   "GROUP BY 1 HAVING count(*) > 1) d", *eq0()))
    for t, col in stg.items():
        if col:
            c.append(Check(f"UNIQ_{t}_grain", "uniqueness", f"staging.{t} has one row per CCN x measure",
                           f"SELECT count(*) FROM (SELECT dw.norm_ccn(facility_id), {col} FROM staging.{t} "
                           f"GROUP BY 1, 2 HAVING count(*) > 1) d", *eq0()))

    # ---------------- validity
    for t in stg:
        c.append(Check(f"VALID_{t}_ccn_format", "validity", f"staging.{t}: every CCN is 6 letters/digits after padding",
                       f"SELECT count(*) FROM staging.{t} WHERE dw.norm_ccn(facility_id) !~ '^[0-9A-Z]{{6}}$'", *eq0()))
    c.append(Check("VALID_err_range", "validity", "Excess readmission ratio is between 0.5 and 2.0",
                   "SELECT count(*) FROM dw.fact_readmission WHERE excess_readmission_ratio NOT BETWEEN 0.5 AND 2.0",
                   *eq0(), "warning"))
    c.append(Check("VALID_readm_rates_range", "validity", "Predicted and expected readmission rates are 0-100%",
                   "SELECT count(*) FROM dw.fact_readmission WHERE predicted_readmission_rate NOT BETWEEN 0 AND 100 "
                   "OR expected_readmission_rate NOT BETWEEN 0 AND 100", *eq0()))
    c.append(Check("VALID_err_text_codes", "validity",
                   "Non-numeric values in Excess Readmission Ratio are only known CMS codes",
                   f"SELECT count(*) FROM staging.hrrp WHERE excess_readmission_ratio IS NOT NULL "
                   f"AND dw.to_num(excess_readmission_ratio) IS NULL "
                   f"AND excess_readmission_ratio NOT IN ({', '.join(KNOWN_CODES)})", *eq0(), "warning"))
    c.append(Check("VALID_overall_rating_codes", "validity",
                   "Hospital overall rating is 1-5 or a known CMS code",
                   f"SELECT count(*) FROM staging.general_info WHERE hospital_overall_rating IS NOT NULL "
                   f"AND hospital_overall_rating NOT IN ('1','2','3','4','5', {', '.join(KNOWN_CODES)})", *eq0()))
    c.append(Check("VALID_hcahps_star_codes", "validity",
                   "HCAHPS star rating is 1-5 or a known CMS code",
                   f"SELECT count(*) FROM staging.hcahps WHERE patient_survey_star_rating IS NOT NULL "
                   f"AND patient_survey_star_rating NOT IN ('1','2','3','4','5', {', '.join(KNOWN_CODES)})", *eq0()))
    c.append(Check("VALID_hcahps_percent_range", "validity", "HCAHPS answer percent is 0-100",
                   "SELECT count(*) FROM staging.hcahps WHERE dw.to_num(hcahps_answer_percent) NOT BETWEEN 0 AND 100",
                   *eq0()))
    c.append(Check("VALID_mortality_range", "validity", "Mortality and hip/knee scores are 0-100%",
                   "SELECT count(*) FROM dw.fact_outcome WHERE (measure_id LIKE 'MORT%' OR measure_id = 'COMP_HIP_KNEE') "
                   "AND score NOT BETWEEN 0 AND 100", *eq0()))
    c.append(Check("VALID_mspb_range", "validity", "MSPB ratio is between 0.3 and 3.0",
                   "SELECT count(*) FROM dw.fact_spending WHERE mspb_ratio NOT BETWEEN 0.3 AND 3.0", *eq0(), "warning"))
    c.append(Check("VALID_state_codes", "validity", "Every hospital state is a known US state or territory",
                   "SELECT count(*) FROM dw.dim_hospital WHERE state_code IS NULL "
                   "OR state_code NOT IN (SELECT state_code FROM dw.dim_state)", *eq0()))

    # ---------------- consistency
    c.append(Check("CONS_err_equals_pred_over_exp", "consistency",
                   "Excess readmission ratio = predicted / expected rate (within 0.5%)",
                   "SELECT count(*) FROM dw.fact_readmission WHERE expected_readmission_rate > 0 AND "
                   "abs(excess_readmission_ratio - predicted_readmission_rate / expected_readmission_rate) "
                   "> 0.005 * excess_readmission_ratio", *eq0(), "warning"))
    c.append(Check("CONS_ci_brackets_score", "consistency",
                   "Lower estimate <= score <= higher estimate for outcome measures",
                   "SELECT count(*) FROM dw.fact_outcome WHERE lower_estimate > score OR score > higher_estimate",
                   *eq0(), "warning"))
    c.append(Check("CONS_period_assigned", "consistency", "Every fact row has a measurement period",
                   "SELECT (SELECT count(*) FROM dw.fact_readmission WHERE period_key IS NULL) + "
                   "(SELECT count(*) FROM dw.fact_outcome WHERE period_key IS NULL) + "
                   "(SELECT count(*) FROM dw.fact_patient_experience WHERE period_key IS NULL) + "
                   "(SELECT count(*) FROM dw.fact_spending WHERE period_key IS NULL)", *eq0(), "warning"))

    # ---------------- referential integrity (broken joins)
    for f in ["fact_readmission", "fact_outcome", "fact_patient_experience", "fact_spending"]:
        c.append(Check(f"REF_{f}_hospital", "referential", f"dw.{f}: no orphan hospital keys",
                       f"SELECT count(*) FROM dw.{f} f LEFT JOIN dw.dim_hospital h USING (hospital_key) "
                       f"WHERE h.hospital_key IS NULL", *eq0()))
        c.append(Check(f"REF_{f}_measure", "referential", f"dw.{f}: no orphan measure IDs",
                       f"SELECT count(*) FROM dw.{f} f LEFT JOIN dw.dim_measure m USING (measure_id) "
                       f"WHERE m.measure_id IS NULL", *eq0()))
    c.append(Check("REF_fact_ccn_not_in_general_info", "referential",
                   "Hospitals in measure files but missing from General Information (kept, flagged)",
                   "SELECT count(*) FROM dw.dim_hospital WHERE NOT in_general_info", *eq0(), "warning"))

    # ---------------- reconciliation with source CSVs
    for t in stg:
        c.append(Check(f"RECON_{t}_staging_rows", "reconciliation",
                       f"staging.{t} row count equals the source CSV row count",
                       f"SELECT abs((SELECT count(*) FROM staging.{t}) - "
                       f"(SELECT source_rows FROM audit.load_log WHERE dataset = '{t}'))", *eq0()))
    for t, col, fact in [("hrrp", "measure_name", "fact_readmission"),
                         ("complications_deaths", "measure_id", "fact_outcome"),
                         ("hcahps", "hcahps_measure_id", "fact_patient_experience"),
                         ("mspb", "measure_id", "fact_spending")]:
        c.append(Check(f"RECON_{fact}_rows", "reconciliation",
                       f"dw.{fact} keeps every distinct CCN x measure row from staging.{t}",
                       f"SELECT abs((SELECT count(*) FROM (SELECT DISTINCT dw.norm_ccn(facility_id), {col} "
                       f"FROM staging.{t} WHERE facility_id IS NOT NULL AND {col} IS NOT NULL) s) - "
                       f"(SELECT count(*) FROM dw.{fact}))", *eq0()))
    c.append(Check("RECON_dim_hospital_rows", "reconciliation",
                   "dw.dim_hospital has every distinct CCN in General Information",
                   "SELECT abs((SELECT count(DISTINCT dw.norm_ccn(facility_id)) FROM staging.general_info) - "
                   "(SELECT count(*) FROM dw.dim_hospital WHERE in_general_info))", *eq0()))
    return c


def run_checks(eng: Engine) -> tuple[list[Result], str]:
    run_id = dt.datetime.now().strftime("%Y%m%dT%H%M%S.%f")
    results: list[Result] = []
    with eng.begin() as conn:
        for chk in checks():
            try:
                value = conn.execute(text(chk.sql)).scalar()
                value = float(value) if value is not None else 0.0
                observed = f"{value:g}" + ("%" if "%" in chk.expected else "")
                passed = chk.rule(value)
            except Exception as exc:  # a broken check is a failed check
                conn.rollback()
                observed, passed = f"query failed: {exc.__class__.__name__}", False
            results.append(Result(chk.check_id, chk.category, chk.description, chk.severity,
                                  chk.expected, observed, passed))
        for r in results:
            conn.execute(text("""INSERT INTO audit.dq_results (run_id, check_id, category, description, severity,
                                 expected, observed, passed) VALUES (:run, :id, :cat, :d, :sev, :e, :o, :p)"""),
                         {"run": run_id, "id": r.check_id, "cat": r.category, "d": r.description,
                          "sev": r.severity, "e": r.expected, "o": r.observed, "p": r.passed})
    return results, run_id


def write_report(results: list[Result], run_id: str) -> str:
    config.REPORTS_DIR.mkdir(exist_ok=True)
    errors = sum(1 for r in results if not r.passed and r.severity == "error")
    warnings = sum(1 for r in results if not r.passed and r.severity == "warning")
    src = config.env("HPA_DATA_SOURCE", config.DATA_SOURCE)
    lines = [
        "# Data-quality results", "",
        f"Run `{run_id}` on data source **{src}**"
        + (" (synthetic fixtures, not real CMS data)" if src == "fixtures" else "") + ".", "",
        f"**{len(results)} checks: {len(results) - errors - warnings} passed, {errors} errors, {warnings} warnings.**", "",
        "| Check | Category | Description | Severity | Expected | Observed | Result |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in results:
        status = "PASS" if r.passed else ("FAIL" if r.severity == "error" else "WARN")
        lines.append(f"| `{r.check_id}` | {r.category} | {r.description} | {r.severity} | {r.expected} | "
                     f"{r.observed} | {status} |")
    path = config.REPORTS_DIR / "dq_report.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return str(path)
