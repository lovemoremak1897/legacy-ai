from app.intelligence import core


def test_health_does_not_expose_credentials(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "secret-test-value")
    result = core.get_health()
    assert "secret-test-value" not in str(result)
    assert "openai" in result["configured_providers"]


def test_catalog_uses_environment_model(monkeypatch):
    monkeypatch.setenv("KIMI_API_KEY", "test")
    monkeypatch.setenv("KIMI_MODEL", "custom-kimi-model")
    item = next(x for x in core.get_catalog() if x["provider"] == "kimi")
    assert item["model"] == "custom-kimi-model"
    assert item["configured"] is True


def test_task_routing_and_fallback(monkeypatch):
    for name, provider in core.PROVIDERS.items():
        monkeypatch.setenv(provider.key_env, "test-key")
    calls = []

    def fake_call(provider, prompt, system, max_tokens):
        calls.append(provider.name)
        if provider.name == "anthropic":
            raise RuntimeError("simulated outage")
        return "verified test response", {"input_tokens": 10}

    monkeypatch.setattr(core, "_call", fake_call)
    result = core.ask("test", task="reasoning")
    assert result["provider"] == "openai"
    assert result["fallback_used"] is True
    assert calls[:2] == ["anthropic", "openai"]


def test_no_provider_configured_raises(monkeypatch):
    for provider in core.PROVIDERS.values():
        monkeypatch.delenv(provider.key_env, raising=False)
    try:
        core.ask("hello")
    except RuntimeError as exc:
        assert "No AI providers" in str(exc)
    else:
        raise AssertionError("Expected missing-provider error")


def test_openai_uses_responses_api(monkeypatch):
    from types import SimpleNamespace
    provider = core.PROVIDERS["openai"]
    monkeypatch.setenv(provider.key_env, "test-key")
    captured = {}

    def fake_post(url, **kwargs):
        captured["url"] = url
        captured["kwargs"] = kwargs
        return SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {"output": [{"content": [{"type": "output_text", "text": "hello"}]}],
                          "usage": {"input_tokens": 2, "output_tokens": 3}},
        )

    monkeypatch.setattr(core.requests, "post", fake_post)
    text, usage = core._call(provider, "prompt", "system", 100)
    assert text == "hello"
    assert usage["input_tokens"] == 2
    assert captured["url"].endswith("/responses")
    assert captured["kwargs"]["headers"]["Authorization"] == "Bearer test-key"


def test_gemini_key_is_sent_in_header(monkeypatch):
    from types import SimpleNamespace
    provider = core.PROVIDERS["gemini"]
    monkeypatch.setenv(provider.key_env, "gemini-test-key")
    captured = {}

    def fake_post(url, **kwargs):
        captured["url"] = url
        captured["kwargs"] = kwargs
        return SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {"candidates": [{"content": {"parts": [{"text": "hello"}]}}],
                          "usageMetadata": {"promptTokenCount": 2}},
        )

    monkeypatch.setattr(core.requests, "post", fake_post)
    text, usage = core._call(provider, "prompt", "system", 100)
    assert text == "hello"
    assert usage["promptTokenCount"] == 2
    assert captured["kwargs"]["headers"]["x-goog-api-key"] == "gemini-test-key"
    assert "key=" not in captured["url"]
