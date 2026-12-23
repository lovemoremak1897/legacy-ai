from types import SimpleNamespace

import pytest
import requests

from app.intelligence import core


def reset_breaker():
    core._record_success()


def test_health_does_not_expose_credentials(monkeypatch):
    reset_breaker()
    monkeypatch.setenv("OPENAI_API_KEY", "secret-test-value")
    result = core.get_health()
    assert "secret-test-value" not in str(result)
    assert result["configured_providers"] == ["openai"]


def test_catalog_uses_configured_model(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test")
    monkeypatch.setenv("OPENAI_MODEL", "custom-openai-model")
    assert core.get_catalog()[0]["model"] == "custom-openai-model"


def test_no_provider_configured_raises(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="not configured"):
        core.ask("hello")


def test_openai_uses_responses_api_and_store_false(monkeypatch):
    reset_breaker()
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    captured = {}

    def fake_post(url, **kwargs):
        captured["url"] = url
        captured["kwargs"] = kwargs
        return SimpleNamespace(raise_for_status=lambda: None, json=lambda: {
            "output": [{"content": [{"type": "output_text", "text": "hello"}]}],
            "usage": {"input_tokens": 2, "output_tokens": 3},
        })

    monkeypatch.setattr(core.requests, "post", fake_post)
    result = core.ask("prompt")
    assert result["text"] == "hello"
    assert result["usage"]["input_tokens"] == 2
    assert captured["url"].endswith("/responses")
    assert captured["kwargs"]["json"]["store"] is False
    assert captured["kwargs"]["headers"]["Authorization"] == "Bearer test-key"


def test_transient_failure_retries_then_succeeds(monkeypatch):
    reset_breaker()
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setattr(core.time, "sleep", lambda _: None)
    calls = {"n": 0}

    def fake_call(*args):
        calls["n"] += 1
        if calls["n"] == 1:
            raise requests.Timeout("timeout")
        return "recovered", {"input_tokens": 1}

    monkeypatch.setattr(core, "_call_openai", fake_call)
    result = core.ask("prompt")
    assert result["text"] == "recovered"
    assert result["attempts"] == 2


def test_non_retryable_failure_is_not_retried(monkeypatch):
    reset_breaker()
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    calls = {"n": 0}

    def fake_call(*args):
        calls["n"] += 1
        raise ValueError("bad request")

    monkeypatch.setattr(core, "_call_openai", fake_call)
    with pytest.raises(RuntimeError, match="retry policy"):
        core.ask("prompt")
    assert calls["n"] == 1


def test_prompt_length_is_bounded(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    with pytest.raises(ValueError, match="character limit"):
        core.ask("x" * (core.MAX_PROMPT_CHARS + 1))


def test_review_requires_distinct_model(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_MODEL", "model-a")
    monkeypatch.setenv("OPENAI_REVIEW_MODEL", "model-a")
    assert core.review_model_available() is False
    monkeypatch.setenv("OPENAI_REVIEW_MODEL", "model-b")
    assert core.review_model_available() is True
