"""Data-quality tests. Each negative test plants one defect in staging and
checks that the matching check catches it, then restores clean data."""
from __future__ import annotations

from sqlalchemy import text

from conftest import rebuild
from hpa import pipeline
from hpa.dq.checks import run_checks


def results_by_id(eng):
    results, _ = run_checks(eng)
    return {r.check_id: r for r in results}


def test_clean_fixtures_have_no_errors(warehouse):
    res = results_by_id(warehouse)
    errors = [r for r in res.values() if not r.passed and r.severity == "error"]
    assert errors == [], [f"{r.check_id}: {r.observed}" for r in errors]


def test_orphan_hospitals_are_flagged_not_dropped(warehouse):
    res = results_by_id(warehouse)
    assert res["REF_fact_ccn_not_in_general_info"].observed == "2"
    with warehouse.connect() as c:
        kept = c.execute(text("SELECT count(*) FROM dw.fact_readmission f JOIN dw.dim_hospital h "
                              "USING (hospital_key) WHERE NOT h.in_general_info")).scalar()
    assert kept > 0


def test_duplicate_row_is_caught(warehouse):
    with warehouse.begin() as c:
        c.execute(text("INSERT INTO staging.hrrp SELECT * FROM staging.hrrp LIMIT 1"))
    try:
        res = results_by_id(warehouse)
        assert not res["UNIQ_hrrp_grain"].passed
        assert not res["RECON_hrrp_staging_rows"].passed
    finally:
        rebuild(warehouse)


def test_out_of_range_percent_is_caught(warehouse):
    with warehouse.begin() as c:
        c.execute(text("UPDATE staging.hcahps SET hcahps_answer_percent = '150' WHERE ctid IN "
                       "(SELECT ctid FROM staging.hcahps WHERE hcahps_measure_id = 'H_RECMND_DY' LIMIT 1)"))
    try:
        assert not results_by_id(warehouse)["VALID_hcahps_percent_range"].passed
    finally:
        rebuild(warehouse)


def test_unknown_text_code_is_caught(warehouse):
    with warehouse.begin() as c:
        c.execute(text("UPDATE staging.general_info SET hospital_overall_rating = 'Five' WHERE ctid IN "
                       "(SELECT ctid FROM staging.general_info LIMIT 1)"))
    try:
        assert not results_by_id(warehouse)["VALID_overall_rating_codes"].passed
    finally:
        rebuild(warehouse)


def test_missing_ccn_is_caught(warehouse):
    with warehouse.begin() as c:
        c.execute(text("UPDATE staging.mspb SET facility_id = NULL WHERE ctid IN (SELECT ctid FROM staging.mspb LIMIT 1)"))
    try:
        assert not results_by_id(warehouse)["COMP_mspb_ccn"].passed
    finally:
        rebuild(warehouse)


def test_parsing_helpers(warehouse):
    with warehouse.connect() as c:
        q = lambda s: c.execute(text(s)).scalar()
        assert q("SELECT dw.to_num('Not Available')") is None
        assert q("SELECT dw.to_num('Too Few to Report')") is None
        assert float(q("SELECT dw.to_num(' 1.0234 ')")) == 1.0234
        assert q("SELECT dw.to_int('1,204')") == 1204
        assert q("SELECT dw.norm_ccn('10001')") == "010001"
        assert str(q("SELECT dw.to_date_us('07/01/2021')")) == "2021-07-01"


def test_suppressed_values_become_null_not_zero(warehouse):
    with warehouse.connect() as c:
        zeros = c.execute(text("SELECT count(*) FROM dw.fact_readmission WHERE excess_readmission_ratio = 0")).scalar()
        nulls = c.execute(text("SELECT count(*) FROM dw.fact_readmission WHERE excess_readmission_ratio IS NULL")).scalar()
    assert zeros == 0 and nulls > 0
