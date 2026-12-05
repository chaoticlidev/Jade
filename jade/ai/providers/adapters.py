"""HTTP adapters for hosted and local text-generation providers.

Every adapter sends requests through the session supplied by its base class,
which is a :class:`SecureSession` in production. Response bodies are parsed
into :class:`ModelResponse`; errors are normalized to the Phase 1 exception
types so the chain can classify them without inspecting HTTP details.
"""
from __future__ import annotations

import os
from typing import Any

from ..errors import (
    Availability,
    ProviderAuthError,
    ProviderRateLimitError,
    ProviderUnavailableError,
)
from .base import ModelProvider, ModelResponse, build_messages, host_from_url

ANTHROPIC_VERSION = "2023-06-01"


def _error_from_body(
    status: int, name: str, body: Any
) -> ProviderAuthError | ProviderRateLimitError | ProviderUnavailableError | None:
    """Classify an error payload, never echoing it back (it may contain keys)."""
    if status == 401 or status == 403:
        return ProviderAuthError(f"{name} rejected the credentials (HTTP {status}).")
    if status == 429:
        return ProviderRateLimitError(f"{name} rate limit reached (HTTP 429).")
    if status >= 500:
        return ProviderUnavailableError(
            f"{name} server error (HTTP {status}).",
            availability=Availability.TEMPORARILY_UNAVAILABLE,
        )
    if status >= 400:
        return ProviderUnavailableError(
            f"{name} rejected the request (HTTP {status}).",
            availability=Availability.TEMPORARILY_UNAVAILABLE,
        )
    if isinstance(body, dict):
        error = body.get("error")
        if isinstance(error, dict) and error:
            code = int(error.get("code") or 0)
            if code in (401, 403):
                return ProviderAuthError(f"{name} rejected the credentials.")
            if code == 429:
                return ProviderRateLimitError(f"{name} rate limit reached.")
            return ProviderUnavailableError(
                f"{name} reported a generation error.",
                availability=Availability.TEMPORARILY_UNAVAILABLE,
            )
    return None


def _check_response(response, name: str) -> dict[str, Any]:
    status = int(getattr(response, "status_code", 200) or 200)
    try:
        body = response.json()
    except Exception:  # noqa: BLE001 - a non-JSON error still has a status
        body = {}
    error = _error_from_body(status, name, body)
    if error is not None:
        raise error
    if not isinstance(body, dict):
        raise ProviderUnavailableError(
            f"{name} returned an invalid response.",
            availability=Availability.TEMPORARILY_UNAVAILABLE,
        )
    return body


class OpenAICompatibleProvider(ModelProvider):
    """Base for providers implementing the OpenAI chat-completions shape."""

    base_url: str = ""
    endpoint_path: str = "/chat/completions"

    def __init__(
        self,
        api_key: str = "",
        model: str | None = None,
        session=None,
        allowed_hosts: list[str] | None = None,
        base_url: str | None = None,
        timeout: float = 120.0,
    ):
        resolved = (base_url or self.base_url or "").rstrip("/")
        if allowed_hosts is None:
            host = self.allowed_host or host_from_url(resolved)
            allowed_hosts = [host] if host else []
        super().__init__(api_key, model, session, allowed_hosts, timeout)
        self.base_url = resolved

    @property
    def endpoint(self) -> str:
        return f"{self.base_url}{self.endpoint_path}"

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def _payload(self, prompt: str, system: str | None) -> dict[str, Any]:
        return {
            "model": self.model,
            "messages": build_messages(prompt, system),
            "stream": False,
        }

    def generate(self, prompt: str, system: str | None = None) -> ModelResponse:
        self.require_configuration()
        response = self.session.post(
            self.endpoint,
            headers=self._headers(),
            json=self._payload(prompt, system),
            timeout=self.timeout,
        )
        data = _check_response(response, self.name)
        choices = data.get("choices") or []
        if not choices:
            raise ProviderUnavailableError(
                f"{self.name} returned no choices.",
                availability=Availability.TEMPORARILY_UNAVAILABLE,
            )
        text = (choices[0].get("message") or {}).get("content") or ""
        usage = data.get("usage") or {}
        # OpenRouter reports actual spend in usage.cost; other providers do not.
        cost = float(usage.get("cost") or 0.0)
        return ModelResponse(
            text=str(text), cost=cost, model=str(data.get("model") or self.model)
        )


class OpenAIProvider(OpenAICompatibleProvider):
    name = "openai"
    allowed_host = "api.openai.com"
    base_url = "https://api.openai.com/v1"
    default_model = "gpt-4o-mini"


class OpenRouterProvider(OpenAICompatibleProvider):
    name = "openrouter"
    allowed_host = "openrouter.ai"
    base_url = "https://openrouter.ai/api/v1"
    default_model = "openai/gpt-4o-mini"


class GroqProvider(OpenAICompatibleProvider):
    name = "groq"
    allowed_host = "api.groq.com"
    base_url = "https://api.groq.com/openai/v1"
    default_model = "llama-3.3-70b-versatile"
    default_rate_limit = 30


class DeepSeekProvider(OpenAICompatibleProvider):
    name = "deepseek"
    allowed_host = "api.deepseek.com"
    base_url = "https://api.deepseek.com/v1"
    default_model = "deepseek-chat"


class NVIDIAProvider(OpenAICompatibleProvider):
    name = "nvidia"
    allowed_host = "integrate.api.nvidia.com"
    base_url = "https://integrate.api.nvidia.com/v1"
    default_model = "meta/llama3-8b-instruct"


class GLMProvider(OpenAICompatibleProvider):
    name = "glm"
    allowed_host = "open.bigmodel.cn"
    base_url = "https://open.bigmodel.cn/api/paas/v4"
    default_model = "glm-4-flash"


class KimiProvider(OpenAICompatibleProvider):
    name = "kimi"
    allowed_host = "api.moonshot.cn"
    base_url = "https://api.moonshot.cn/v1"
    default_model = "moonshot-v1-8k"


class QwenProvider(OpenAICompatibleProvider):
    name = "qwen"
    allowed_host = "dashscope.aliyuncs.com"
    base_url = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    default_model = "qwen-plus"


class MistralProvider(OpenAICompatibleProvider):
    name = "mistral"
    allowed_host = "api.mistral.ai"
    base_url = "https://api.mistral.ai/v1"
    default_model = "mistral-small-latest"


class CustomOpenAIProvider(OpenAICompatibleProvider):
    """An OpenAI-compatible provider at a user-supplied endpoint."""

    name = "custom"
    default_model = "default"

    def __init__(
        self,
        api_key: str = "",
        model: str | None = None,
        session=None,
        allowed_hosts: list[str] | None = None,
        base_url: str = "",
        timeout: float = 120.0,
    ):
        if not base_url and not session:
            raise ProviderUnavailableError(
                "Custom endpoint is not configured: set its base URL.",
                availability=Availability.NOT_CONFIGURED,
            )
        super().__init__(api_key, model, session, allowed_hosts, base_url, timeout)


class AntLingProvider(CustomOpenAIProvider):
    """Ant Ling via its OpenAI-compatible gateway.

    The catalog default is ``https://api.ant-ling.com/v1``. The base URL stays
    editable through ``ANT_LING_BASE_URL`` or the constructor for regional
    gateways. Model ids are case-sensitive.
    """

    name = "ant_ling"
    allowed_host = "api.ant-ling.com"
    base_url = "https://api.ant-ling.com/v1"
    default_model = "Ling-3.1-flash"
    MODELS = (
        "Ling-3.1-flash",
        "Ling-3.0-flash",
        "Ling-3.0-flash-VL",
        "Ling-3.0-tiny",
    )

    def __init__(self, api_key: str = "", model=None, session=None, allowed_hosts=None,
                 base_url: str | None = None, timeout: float = 120.0):
        base_url = base_url or os.getenv("ANT_LING_BASE_URL", self.base_url)
        super().__init__(api_key, model, session, allowed_hosts, base_url, timeout)


class AnthropicProvider(ModelProvider):
    """Anthropic Messages API adapter."""

    name = "anthropic"
    allowed_host = "api.anthropic.com"
    base_url = "https://api.anthropic.com/v1"
    endpoint_path = "/messages"
    default_model = "claude-3-5-haiku-latest"
    default_rate_limit = 60

    def __init__(
        self,
        api_key: str = "",
        model: str | None = None,
        session=None,
        allowed_hosts: list[str] | None = None,
        base_url: str | None = None,
        timeout: float = 120.0,
    ):
        super().__init__(
            api_key, model, session, allowed_hosts or [self.allowed_host], timeout
        )
        self.base_url = (base_url or self.base_url).rstrip("/")

    @property
    def endpoint(self) -> str:
        return f"{self.base_url}{self.endpoint_path}"

    def generate(self, prompt: str, system: str | None = None) -> ModelResponse:
        self.require_configuration()
        payload: dict[str, Any] = {
            "model": self.model,
            "max_tokens": 1024,
            "messages": [{"role": "user", "content": prompt}],
        }
        if system:
            payload["system"] = system
        response = self.session.post(
            self.endpoint,
            headers={
                "x-api-key": self.api_key,
                "anthropic-version": ANTHROPIC_VERSION,
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=self.timeout,
        )
        data = _check_response(response, self.name)
        blocks = data.get("content") or []
        text = "".join(
            str(block.get("text") or "")
            for block in blocks
            if isinstance(block, dict) and block.get("type") == "text"
        )
        return ModelResponse(text=text, cost=0.0, model=str(data.get("model") or self.model))


class GoogleProvider(ModelProvider):
    """Google Gemini generateContent adapter."""

    name = "google"
    allowed_host = "generativelanguage.googleapis.com"
    base_url = "https://generativelanguage.googleapis.com/v1beta"
    default_model = "gemini-2.0-flash"

    def __init__(
        self,
        api_key: str = "",
        model: str | None = None,
        session=None,
        allowed_hosts: list[str] | None = None,
        timeout: float = 120.0,
    ):
        super().__init__(
            api_key, model, session, allowed_hosts or [self.allowed_host], timeout
        )

    @property
    def endpoint(self) -> str:
        return f"{self.base_url}/models/{self.model}:generateContent"

    def generate(self, prompt: str, system: str | None = None) -> ModelResponse:
        self.require_configuration()
        text = f"{system}\n\n{prompt}" if system else prompt
        response = self.session.post(
            self.endpoint,
            headers={"x-goog-api-key": self.api_key, "Content-Type": "application/json"},
            json={"contents": [{"parts": [{"text": text}]}]},
            timeout=self.timeout,
        )
        data = _check_response(response, self.name)
        parts = [
            part.get("text") or ""
            for candidate in data.get("candidates") or []
            for part in ((candidate.get("content") or {}).get("parts") or [])
            if isinstance(part, dict)
        ]
        return ModelResponse(
            text="".join(str(part) for part in parts),
            cost=0.0,
            model=str(data.get("modelVersion") or self.model),
        )


class OllamaProvider(ModelProvider):
    """Local Ollama chat adapter (HTTP to localhost is allowed by SecureSession)."""

    name = "ollama"
    base_url = "http://localhost:11434"
    default_model = "qwen2.5:1.5b"
    default_rate_limit = 600
    requires_key = False

    def __init__(
        self,
        api_key: str = "",
        model: str | None = None,
        session=None,
        allowed_hosts: list[str] | None = None,
        base_url: str | None = None,
        timeout: float = 120.0,
    ):
        resolved = (base_url or os.getenv("OLLAMA_URL", self.base_url)).rstrip("/")
        if allowed_hosts is None:
            host = host_from_url(resolved)
            allowed_hosts = sorted({"localhost", "127.0.0.1", host} if host else ["localhost"])
        super().__init__(api_key, model, session, allowed_hosts, timeout)
        self.base_url = resolved

    @property
    def endpoint(self) -> str:
        return f"{self.base_url}/api/chat"

    def generate(self, prompt: str, system: str | None = None) -> ModelResponse:
        response = self.session.post(
            self.endpoint,
            json={
                "model": self.model,
                "messages": build_messages(prompt, system),
                "stream": False,
            },
            timeout=self.timeout,
        )
        data = _check_response(response, self.name)
        text = (data.get("message") or {}).get("content") or ""
        return ModelResponse(
            text=str(text).strip(), cost=0.0, model=str(data.get("model") or self.model)
        )
