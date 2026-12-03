"""The harness must score a correct assistant as correct and catch wrong ones."""
from __future__ import annotations

import os

import pandas as pd
import pytest

from conftest import TEST_URL


@pytest.fixture(scope="module")
def setup(warehouse):
    os.environ["DATABASE_URL"] = TEST_URL
    from hpa import config

    config.DATABASE_URL = TEST_URL
    from hpa.assistant.agent import Assistant
    from hpa.assistant.rag import get_retriever
    from hpa.eval import harness

    return Assistant, get_retriever("bm25"), harness


def make(setup, script):
    Assistant, retriever, _ = setup
    from hpa.assistant.llm import ScriptedProvider

    return Assistant(provider=ScriptedProvider(script), db_url=TEST_URL, retriever=retriever)


def test_oracle_scores_100_percent(setup):
    Assistant, retriever, harness = setup
    qs = harness.load_questions()
    a = Assistant(provider=harness.oracle_provider(qs), db_url=TEST_URL, retriever=retriever)
    results = harness.evaluate(a, qs)
    assert len(qs) == 40
    assert [r.id for r in results if not r.correct] == []


def test_wrong_query_is_marked_incorrect(setup):
    _, _, harness = setup
    q = next(q for q in harness.load_questions() if q["id"] == "q05")
    wrong = "SELECT count(*) FROM dw.fact_readmission WHERE condition_code = 'HF' AND excess_readmission_ratio > 1"
    a = make(setup, lambda _: [[("run_sql", {"query": wrong})], "There are many."])
    assert not harness.evaluate(a, [q])[0].correct


def test_null_ranking_pitfall_is_fixed_by_guardrail(setup):
    """Ordering DESC without NULLS LAST would put Maryland (no HRRP data) first; the guardrail (Fix 3c) adds NULLS LAST."""
    _, _, harness = setup
    q = next(q for q in harness.load_questions() if q["id"] == "q11")
    sql = ("SELECT state_code, avg_excess_readmission_ratio FROM bi.v_state_summary "
           "ORDER BY avg_excess_readmission_ratio DESC LIMIT 5")
    a = make(setup, lambda _: [[("run_sql", {"query": sql})], "Top states listed."])
    r = harness.evaluate(a, [q])[0]
    assert "NULLS LAST" in r.assistant_sql


def test_wrong_filter_is_still_caught(setup):
    """A query on the wrong condition still fails, even after the guardrail rewrites it."""
    _, _, harness = setup
    q = next(q for q in harness.load_questions() if q["id"] == "q11")
    wrong = ("SELECT h.state_code FROM dw.fact_readmission f JOIN dw.dim_hospital h USING (hospital_key) "
             "WHERE f.condition_code = 'PN' GROUP BY 1 ORDER BY avg(f.excess_readmission_ratio) DESC LIMIT 5")
    a = make(setup, lambda _: [[("run_sql", {"query": wrong})], "Top states listed."])
    assert not harness.evaluate(a, [q])[0].correct


def test_invented_number_and_fake_citation_are_flagged(setup):
    _, _, harness = setup
    q = next(q for q in harness.load_questions() if q["id"] == "q33")
    a = make(setup, lambda _: [[("search_cms_docs", {"query": q["question"]})],
                               "Predicted over expected; 42.7% of hospitals have more readmissions [S9]."])
    r = harness.evaluate(a, [q])[0]
    assert not r.citations_valid and not r.correct
    assert "42.7%" in r.ungrounded_numbers


def test_definition_without_citation_fails(setup):
    _, _, harness = setup
    q = next(q for q in harness.load_questions() if q["id"] == "q37")
    a = make(setup, lambda _: ["PSI 90 is a composite of patient safety indicators."])
    r = harness.evaluate(a, [q])[0]
    assert not r.correct and "no citation" in r.detail


def test_compare_helpers(setup):
    _, _, harness = setup
    gold = pd.DataFrame({"state_code": ["MI", "AZ"], "v": [1.04, 1.03]})
    assert harness.compare(gold, pd.DataFrame({"s": ["MI", "AZ"]}), "ordered", ["state_code"])[0]
    assert not harness.compare(gold, pd.DataFrame({"s": ["AZ", "MI"]}), "ordered", ["state_code"])[0]
    assert harness.compare(gold, pd.DataFrame({"s": ["AZ", "MI"]}), "set", ["state_code"])[0]
    assert harness.compare(pd.DataFrame({"x": [47.7]}), pd.DataFrame({"pct": [0.477]}), "scalar", None)[0]
