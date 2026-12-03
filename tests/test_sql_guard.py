import pytest

from hpa.assistant.sql_guard import SQLGuardError, validate


@pytest.mark.parametrize("sql", [
    "SELECT state_code, avg_excess_readmission_ratio FROM bi.v_state_summary ORDER BY 2 DESC LIMIT 5",
    "WITH x AS (SELECT * FROM dw.fact_readmission) SELECT count(*) FROM x",
    "select h.ccn from dw.dim_hospital h join dw.fact_spending s using (hospital_key)",
    "SELECT 1 FROM bi.v_outcomes UNION SELECT 2 FROM bi.v_outcomes",
])
def test_allows_read_only_selects(sql):
    assert validate(sql).upper().startswith(("SELECT", "WITH"))


@pytest.mark.parametrize("sql", [
    "DELETE FROM dw.dim_hospital",
    "UPDATE dw.dim_hospital SET hospital_name = 'x'",
    "DROP TABLE dw.dim_hospital",
    "INSERT INTO dw.dim_state VALUES ('ZZ', 'Z', 'Z')",
    "SELECT * FROM staging.hrrp",
    "SELECT * FROM audit.dq_results",
    "SELECT * FROM pg_catalog.pg_roles",
    "SELECT * FROM dim_hospital",
    "SELECT pg_sleep(30)",
    "SELECT * FROM dw.dim_hospital; DROP TABLE dw.dim_state",
    "SELECT * INTO dw.copy FROM dw.dim_hospital",
    "SELECT * FROM dw.dim_hospital FOR UPDATE",
    "WITH d AS (DELETE FROM dw.dim_state RETURNING *) SELECT * FROM d",
    "COPY dw.dim_hospital TO '/tmp/x'",
    "",
])
def test_blocks_unsafe_queries(sql):
    with pytest.raises(SQLGuardError):
        validate(sql)


def test_adds_limit_when_missing():
    assert "LIMIT 500" in validate("SELECT * FROM bi.v_hospital_scorecard")


def test_caps_large_limit():
    assert "LIMIT 500" in validate("SELECT * FROM bi.v_hospital_scorecard LIMIT 100000")


def test_keeps_small_limit():
    assert "LIMIT 5" in validate("SELECT * FROM bi.v_hospital_scorecard LIMIT 5")


def test_desc_sorts_put_nulls_last():
    out = validate("SELECT state_code, avg_mspb_ratio FROM bi.v_state_summary ORDER BY avg_mspb_ratio DESC LIMIT 3")
    assert "DESC NULLS LAST" in out


def test_asc_sorts_unchanged():
    out = validate("SELECT state_code FROM bi.v_state_summary ORDER BY avg_mspb_ratio LIMIT 3")
    assert "NULLS" not in out
