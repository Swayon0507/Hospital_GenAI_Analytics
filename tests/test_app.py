"""Headless test of the Streamlit app with a scripted LLM (no API key needed)."""
from __future__ import annotations

from pathlib import Path

import pytest

from conftest import TEST_URL

APP = Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py"


def test_app_answers_a_question(warehouse, monkeypatch):
    testing = pytest.importorskip("streamlit.testing.v1")
    from hpa.assistant import agent as agent_mod
    from hpa.assistant.llm import ScriptedProvider

    sql = ("SELECT state_code, avg_excess_readmission_ratio FROM bi.v_state_summary "
           "ORDER BY 2 DESC NULLS LAST LIMIT 5")
    provider = ScriptedProvider(lambda q: [[("run_sql", {"query": sql}),
                                            ("search_cms_docs", {"query": "excess readmission ratio"})],
                                           "These states have the highest ratios; above 1 means excess [S1]."])
    real_init = agent_mod.Assistant.__init__

    def init(self, provider_=None, db_url=None, retriever=None):
        from hpa.assistant.rag import get_retriever
        real_init(self, provider=provider, db_url=TEST_URL, retriever=get_retriever("bm25"))

    monkeypatch.setattr(agent_mod.Assistant, "__init__", init)
    monkeypatch.setenv("ASSISTANT_DATABASE_URL", TEST_URL)

    at = testing.AppTest.from_file(str(APP), default_timeout=60).run()
    assert not at.exception
    assert any("Demo mode" in w.value for w in at.warning)   # fixtures banner shown
    at.chat_input[0].set_value("Which states have the highest readmission ratios?").run()
    assert not at.exception
    answer = at.chat_message[-1]
    assert "highest ratios" in answer.markdown[0].value
    assert len(at.dataframe) == 1 and len(at.dataframe[0].value) == 5
    assert any("NULLS LAST" in c.value for c in at.code)       # SQL shown to the user
