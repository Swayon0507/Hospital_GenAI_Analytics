"""Fix 3a (no numbers without a query) and 3b (feedback on empty results)."""
from __future__ import annotations

import json

import pytest

from conftest import TEST_URL


@pytest.fixture(scope="module")
def make(warehouse):
    from hpa.assistant.agent import Assistant
    from hpa.assistant.llm import ScriptedProvider
    from hpa.assistant.rag import get_retriever

    def _make(script):
        provider = ScriptedProvider(script)
        return Assistant(provider=provider, db_url=TEST_URL, retriever=get_retriever("bm25")), provider
    return _make


def test_number_without_query_gets_one_push_back(make):
    sql = "SELECT round(avg(mspb_ratio), 3) FROM dw.fact_spending"
    a, _ = make(lambda q: ["The median is 1.00.",                     # invents a number, no query
                           [("run_sql", {"query": sql})],              # after the push-back it queries
                           "The average is the value returned."])
    ans = a.ask("What is the average MSPB ratio?")
    assert len(ans.queries) == 1 and ans.queries[0].ok
    assert ans.text == "The average is the value returned."


def test_definition_without_numbers_is_not_pushed_back(make):
    a, _ = make(lambda q: ["PSI 90 is a composite of patient safety indicators [S1]."])
    ans = a.ask("What is PSI 90?")
    assert ans.steps == 1 and ans.queries == []


def test_push_back_happens_only_once(make):
    a, _ = make(lambda q: ["It is 1.00.", "It is still 1.00."])
    ans = a.ask("What is the median MSPB ratio?")
    assert ans.text == "It is still 1.00." and ans.steps == 2


def test_empty_result_carries_a_note(make):
    a, _ = make(lambda q: ["unused"])
    _, content = a.run_sql("SELECT ccn FROM bi.v_readmissions WHERE measurement_period = 'FY 2026'")
    assert "note" in json.loads(content)
    _, content = a.run_sql("SELECT count(*) FROM bi.v_readmissions")
    assert "note" not in json.loads(content)
