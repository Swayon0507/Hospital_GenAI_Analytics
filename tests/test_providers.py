"""Provider adapters, tested against the SDKs' own response types (no network calls)."""
from __future__ import annotations

import os
from types import SimpleNamespace

import pytest

from hpa.assistant.agent import TOOLS


def test_anthropic_adapter_round_trip(monkeypatch):
    anthropic = pytest.importorskip("anthropic")
    from anthropic.types import Message

    from hpa.assistant.llm import AnthropicProvider

    os.environ.setdefault("ANTHROPIC_API_KEY", "test")
    p = AnthropicProvider(model="test-model")
    seen_calls = []
    fake = Message.model_validate({
        "id": "msg_1", "type": "message", "role": "assistant", "model": "test-model",
        "stop_reason": "tool_use", "stop_sequence": None,
        "usage": {"input_tokens": 1, "output_tokens": 1},
        "content": [{"type": "text", "text": "Let me query."},
                    {"type": "tool_use", "id": "tu_1", "name": "run_sql",
                     "input": {"query": "SELECT 1 FROM bi.v_state_summary"}}],
    })

    def create(**kw):
        seen_calls.append(kw)
        return fake

    monkeypatch.setattr(p.client.messages, "create", create)
    state = p.start("question?")
    text, calls = p.step("system", state, TOOLS)
    assert text == "Let me query." and calls[0].name == "run_sql" and calls[0].id == "tu_1"
    assert {t["name"] for t in seen_calls[0]["tools"]} == {"run_sql", "search_cms_docs"}
    p.add_tool_results(state, [("tu_1", '{"rows": []}')])
    assert state[-1]["content"][0] == {"type": "tool_result", "tool_use_id": "tu_1", "content": '{"rows": []}'}
    assert state[-2]["role"] == "assistant" and state[-2]["content"][1]["type"] == "tool_use"
    # judge calls pass no tools; the adapter must omit the parameter
    p.step("system", state, [])
    assert "tools" not in seen_calls[-1]


def test_openai_adapter_round_trip(monkeypatch):
    pytest.importorskip("openai")
    from openai.types.chat import ChatCompletion

    from hpa.assistant.llm import OpenAIProvider

    os.environ.setdefault("OPENAI_API_KEY", "test")
    p = OpenAIProvider(model="test-model")
    calls_kw = []
    fake = ChatCompletion.model_validate({
        "id": "c1", "object": "chat.completion", "created": 0, "model": "test-model",
        "choices": [{"index": 0, "finish_reason": "tool_calls", "message": {
            "role": "assistant", "content": None,
            "tool_calls": [{"id": "call_1", "type": "function",
                            "function": {"name": "search_cms_docs", "arguments": '{"query": "MSPB"}'}}]}}],
    })
    monkeypatch.setattr(p.client.chat.completions, "create", lambda **kw: calls_kw.append(kw) or fake)
    state = p.start("q")
    text, calls = p.step("system", state, TOOLS)
    assert text == "" and calls[0].args == {"query": "MSPB"}
    assert calls_kw[0]["messages"][0]["role"] == "system" and len(calls_kw[0]["tools"]) == 2
    p.add_tool_results(state, [("call_1", "[]")])
    assert state[-1] == {"role": "tool", "tool_call_id": "call_1", "content": "[]"}
    p.step("system", state, [])
    assert "tools" not in calls_kw[-1]
