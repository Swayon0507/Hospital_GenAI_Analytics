"""LLM providers with tool calling.

Every provider exposes the same three methods, so the agent loop in agent.py
does not depend on which API is used:

    state = provider.start(question, history)
    text, calls = provider.step(system, state, tools)     # appends the model turn to state
    provider.add_tool_results(state, [(call_id, content), ...])
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Callable

from .. import config


@dataclass
class ToolCall:
    id: str
    name: str
    args: dict[str, Any]


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]  # JSON schema


class AnthropicProvider:
    name = "anthropic"

    def __init__(self, model: str | None = None):
        import anthropic

        self.client = anthropic.Anthropic(api_key=config.env("ANTHROPIC_API_KEY"))
        self.model = model or config.env("ANTHROPIC_MODEL", "claude-sonnet-5-5")

    def start(self, question: str, history: list[dict] | None = None) -> list[dict]:
        msgs = [{"role": m["role"], "content": m["content"]} for m in (history or [])]
        return msgs + [{"role": "user", "content": question}]

    def step(self, system: str, state: list[dict], tools: list[Tool]):
        kwargs = {}
        if tools:
            kwargs["tools"] = [{"name": t.name, "description": t.description, "input_schema": t.parameters}
                               for t in tools]
        resp = self.client.messages.create(
            model=self.model, max_tokens=2000, temperature=0, system=system, messages=state, **kwargs)
        state.append({"role": "assistant", "content": [b.model_dump(exclude_none=True) for b in resp.content]})
        text = "".join(b.text for b in resp.content if b.type == "text")
        calls = [ToolCall(b.id, b.name, b.input) for b in resp.content if b.type == "tool_use"]
        return text, calls

    def add_tool_results(self, state: list[dict], results: list[tuple[str, str]]) -> None:
        state.append({"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": cid, "content": content} for cid, content in results]})

    def add_user(self, state: list[dict], text: str) -> None:
        state.append({"role": "user", "content": text})


class OpenAIProvider:
    name = "openai"

    def __init__(self, model: str | None = None):
        from openai import OpenAI

        self.client = OpenAI(api_key=config.env("OPENAI_API_KEY"))
        self.model = model or config.env("OPENAI_MODEL", "gpt-4o-mini")

    def start(self, question: str, history: list[dict] | None = None) -> list[dict]:
        return [{"role": m["role"], "content": m["content"]} for m in (history or [])] + [
            {"role": "user", "content": question}]

    def step(self, system: str, state: list[dict], tools: list[Tool]):
        kwargs = {}
        if tools:
            kwargs["tools"] = [{"type": "function", "function": {"name": t.name, "description": t.description,
                                                                 "parameters": t.parameters}} for t in tools]
        if not self.model.startswith(("gpt-5", "o1", "o3", "o4")):
            kwargs["temperature"] = 0  # GPT-5 / reasoning models reject a temperature setting
        resp = self.client.chat.completions.create(
            model=self.model, messages=[{"role": "system", "content": system}] + state, **kwargs)
        msg = resp.choices[0].message
        state.append(msg.model_dump(exclude_none=True))
        calls = [ToolCall(tc.id, tc.function.name, json.loads(tc.function.arguments or "{}"))
                 for tc in (msg.tool_calls or [])]
        return msg.content or "", calls

    def add_tool_results(self, state: list[dict], results: list[tuple[str, str]]) -> None:
        for cid, content in results:
            state.append({"role": "tool", "tool_call_id": cid, "content": content})

    def add_user(self, state: list[dict], text: str) -> None:
        state.append({"role": "user", "content": text})


@dataclass
class ScriptedProvider:
    """Offline provider for tests and for checking the evaluation harness.

    `script(question)` returns a list of turns. A turn is either a list of
    (tool_name, args) calls or a final answer string. It makes no model calls,
    so results from it measure the plumbing, never the assistant's accuracy.
    """

    script: Callable[[str], list]
    name: str = "scripted"
    _turns: dict = field(default_factory=dict)

    def start(self, question: str, history=None):
        return {"question": question, "turn": 0, "turns": self.script(question)}

    def step(self, system, state, tools):
        turns = state["turns"]
        turn = turns[min(state["turn"], len(turns) - 1)]
        state["turn"] += 1
        if isinstance(turn, str):
            return turn, []
        return "", [ToolCall(f"call_{state['turn']}_{i}", n, a) for i, (n, a) in enumerate(turn)]

    def add_tool_results(self, state, results):
        state.setdefault("results", []).append(results)

    def add_user(self, state, text):
        state.setdefault("user_messages", []).append(text)


def get_provider(name: str | None = None):
    name = (name or config.env("LLM_PROVIDER", "anthropic")).lower()
    if name == "anthropic":
        return AnthropicProvider()
    if name == "openai":
        return OpenAIProvider()
    raise ValueError(f"Unknown LLM_PROVIDER {name!r}; use anthropic or openai.")
