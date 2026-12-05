"""Tests for the HTTP provider adapters (all transport is mocked)."""
from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from jade.ai.errors import (
    Availability,
    ProviderAuthError,
    ProviderRateLimitError,
    ProviderUnavailableError,
)
from jade.ai.providers import (
    ALL_ADAPTERS,
    AnthropicProvider,
    AntLingProvider,
    CustomOpenAIProvider,
    GoogleProvider,
    GroqProvider,
    OllamaProvider,
    OpenAIProvider,
    OpenRouterProvider,
)
from jade.network.secure import SecureSession


def _session(payload: dict, status: int = 200):
    session = MagicMock()
    response = MagicMock()
    response.status_code = status
    response.json.return_value = payload
    session.post.return_value = response
    return session


def _openai_payload(text="Bonjour"):
    return {
        "id": "chatcmpl-1",
        "model": "gpt-4o-mini",
        "choices": [{"message": {"role": "assistant", "content": text}}],
        "usage": {"prompt_tokens": 5, "completion_tokens": 2},
    }


def test_openai_uses_secure_session_and_chat_endpoint():
    provider = OpenAIProvider(api_key="secret-key")
    assert isinstance(provider.session, SecureSession)
    assert provider.session.allowed_hosts == ("api.openai.com",)

    session = _session(_openai_payload())
    provider = OpenAIProvider(api_key="secret-key", session=session)
    result = provider.generate("hi", system="be brief")
    args, kwargs = session.post.call_args
    assert args[0] == "https://api.openai.com/v1/chat/completions"
    assert kwargs["headers"]["Authorization"] == "Bearer secret-key"
    assert kwargs["json"]["messages"][0] == {"role": "system", "content": "be brief"}
    assert result.text == "Bonjour"
    assert result.cost == 0.0
    assert result.model == "gpt-4o-mini"


def test_openrouter_reports_cost_and_parses_body_errors():
    payload = _openai_payload()
    payload["usage"]["cost"] = 0.00012
    session = _session(payload)
    result = OpenRouterProvider(api_key="key", session=session).generate("hi")
    assert result.cost == pytest.approx(0.00012)

    session = _session({"error": {"code": 401, "message": "bad"}})
    with pytest.raises(ProviderAuthError):
        OpenRouterProvider(api_key="key", session=session).generate("hi")


def test_anthropic_uses_messages_api_headers():
    session = _session({
        "model": "claude-3-5-haiku-latest",
        "content": [{"type": "text", "text": "hello"}],
    })
    provider = AnthropicProvider(api_key="key", session=session)
    result = provider.generate("hi", system="brief")
    args, kwargs = session.post.call_args
    assert args[0] == "https://api.anthropic.com/v1/messages"
    assert kwargs["headers"]["x-api-key"] == "key"
    assert kwargs["headers"]["anthropic-version"] == "2023-06-01"
    assert kwargs["json"]["max_tokens"] == 1024
    assert kwargs["json"]["system"] == "brief"
    assert result.text == "hello"


def test_google_uses_generate_content():
    session = _session({
        "candidates": [{"content": {"parts": [{"text": "answer"}]}}],
        "modelVersion": "gemini-2.0-flash",
    })
    provider = GoogleProvider(api_key="key", session=session)
    result = provider.generate("question")
    args, kwargs = session.post.call_args
    assert "models/gemini-2.0-flash:generateContent" in args[0]
    assert kwargs["headers"]["x-goog-api-key"] == "key"
    assert kwargs["json"]["contents"][0]["parts"][0]["text"] == "question"
    assert result.text == "answer"


def test_ollama_posts_to_localhost():
    session = _session({"model": "qwen2.5:1.5b", "message": {"content": " local "}})
    provider = OllamaProvider(session=session)
    result = provider.generate("hi")
    args, _ = session.post.call_args
    assert args[0] == "http://localhost:11434/api/chat"
    assert result.text == "local"
    assert result.cost == 0.0


def test_custom_endpoint_uses_configured_base_url():
    session = _session(_openai_payload())
    base_url = "https://" + "llm.example-corp.test" + "/v1"
    provider = CustomOpenAIProvider(api_key="key", session=session, base_url=base_url)
    provider.generate("hi")
    args, _ = session.post.call_args
    assert args[0] == base_url + "/chat/completions"


def test_status_codes_map_to_exception_types():
    for status, expected in (
        (401, ProviderAuthError),
        (403, ProviderAuthError),
        (429, ProviderRateLimitError),
        (503, ProviderUnavailableError),
    ):
        session = _session({}, status=status)
        provider = OpenAIProvider(api_key="secret-key", session=session)
        with pytest.raises(expected):
            provider.generate("hi")


def test_error_messages_never_include_the_api_key():
    session = _session({}, status=401)
    provider = OpenAIProvider(api_key="super-secret-key", session=session)
    with pytest.raises(ProviderAuthError) as exc:
        provider.generate("hi")
    assert "super-secret-key" not in str(exc.value)


def test_missing_key_is_not_configured():
    provider = OpenAIProvider(api_key="", session=MagicMock())
    with pytest.raises(ProviderUnavailableError) as exc:
        provider.generate("hi")
    assert exc.value.availability == Availability.NOT_CONFIGURED


def test_custom_provider_without_endpoint_is_not_configured():
    with pytest.raises(ProviderUnavailableError):
        CustomOpenAIProvider(api_key="key")


def test_groq_uses_openai_compatible_endpoint():
    assert GroqProvider.default_rate_limit == 30
    session = _session(_openai_payload("groq answer"))
    provider = GroqProvider(api_key="key", session=session)
    result = provider.generate("hi")
    args, kwargs = session.post.call_args
    assert args[0] == "https://api.groq.com/openai/v1/chat/completions"
    assert kwargs["headers"]["Authorization"] == "Bearer key"
    assert result.text == "groq answer"


def test_ant_ling_uses_catalog_defaults():
    assert AntLingProvider.base_url == "https://api.ant-ling.com/v1"
    assert AntLingProvider.default_model == "Ling-3.1-flash"
    assert "Ling-3.0-tiny" in AntLingProvider.MODELS

    secure = AntLingProvider(api_key="key")
    assert "api.ant-ling.com" in secure.session.allowed_hosts

    session = _session(_openai_payload("ling answer"))
    provider = AntLingProvider(api_key="key", session=session)
    result = provider.generate("hi")
    args, kwargs = session.post.call_args
    assert args[0] == "https://api.ant-ling.com/v1/chat/completions"
    assert kwargs["json"]["model"] == "Ling-3.1-flash"
    assert result.text == "ling answer"


def test_all_adapters_registered():
    names = {adapter.name for adapter in ALL_ADAPTERS}
    assert {"openai", "groq", "ant_ling", "openrouter", "ollama"} <= names
