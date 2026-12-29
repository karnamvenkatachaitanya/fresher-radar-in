"""Tests verifying task-based AI routing and automatic 429 rate-limit failover to Ollama."""

from __future__ import annotations

import pytest

from app.services import ollama_ai


@pytest.mark.asyncio
async def test_ai_router_fails_over_from_groq_429_to_ollama(monkeypatch):
    ollama_ai.reset_router_state()
    monkeypatch.setenv("GROQ_API_KEY", "test-fake-key")

    calls: list[str] = []

    async def fake_detect():
        return True, ["qwen3:4b", "llama3:latest"], "nomic-embed-text:latest"

    async def fake_groq(model, messages, **kwargs):
        calls.append(f"groq:{model}")
        raise ollama_ai.RateLimitError(f"429 rate limit on {model}", retry_after=60.0)

    async def fake_ollama(model, messages, **kwargs):
        calls.append(f"ollama:{model}")
        return '{"ok": true}',

    monkeypatch.setattr(ollama_ai, "_detect_ollama_models", fake_detect)
    monkeypatch.setattr(ollama_ai, "_call_groq", fake_groq)

    async def fake_ollama_str(model, messages, **kwargs):
        calls.append(f"ollama:{model}")
        return '{"ok": true}'

    monkeypatch.setattr(ollama_ai, "_call_ollama", fake_ollama_str)

    # First call hits fast Groq -> 429 -> smart Groq -> 429 -> fails over to Ollama qwen3:4b!
    out, used, trace = await ollama_ai.route_chat("search_parse", [{"role": "user", "content": "hi"}], json_mode=True)
    assert used == "ollama:qwen3:4b"
    assert calls == [
        "groq:llama-3.1-8b-instant",
        "groq:llama-3.3-70b-versatile",
        "ollama:qwen3:4b",
    ]
    assert len(trace) == 2

    # Second call skips cooling-down Groq models immediately and goes straight to Ollama!
    calls.clear()
    out2, used2, trace2 = await ollama_ai.route_chat("search_parse", [{"role": "user", "content": "hi"}], json_mode=True)
    assert used2 == "ollama:qwen3:4b"
    assert calls == ["ollama:qwen3:4b"]
    assert any("cooldown" in t for t in trace2)

    status = await ollama_ai.get_ollama_status()
    assert status["hits"]["ollama:qwen3:4b"] == 2
    assert len(status["active_cooldowns"]) == 2
