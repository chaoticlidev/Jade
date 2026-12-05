"""AI model provider orchestration."""
from __future__ import annotations

from ..errors import (
    AllProvidersUnavailable,
    Attempt,
    Availability,
    ProviderAuthError,
    ProviderError,
    ProviderRateLimitError,
    ProviderUnavailableError,
    availability_message,
)
from .adapters import (
    AnthropicProvider,
    AntLingProvider,
    CustomOpenAIProvider,
    DeepSeekProvider,
    GLMProvider,
    GoogleProvider,
    GroqProvider,
    KimiProvider,
    MistralProvider,
    NVIDIAProvider,
    OllamaProvider,
    OpenAIProvider,
    OpenRouterProvider,
    QwenProvider,
)
from .availability import classify_failure
from .base import ModelProvider, ModelResponse
from .chain import BACKOFF_SCHEDULE, ChainResult, ProviderChain
from .cost import CostTracker
from .rate_limit import RateLimiter

__all__ = [
    "ALL_ADAPTERS",
    "BACKOFF_SCHEDULE",
    "AllProvidersUnavailable",
    "AnthropicProvider",
    "AntLingProvider",
    "Attempt",
    "Availability",
    "ChainResult",
    "CostTracker",
    "CustomOpenAIProvider",
    "DeepSeekProvider",
    "GLMProvider",
    "GoogleProvider",
    "GroqProvider",
    "KimiProvider",
    "MistralProvider",
    "ModelProvider",
    "ModelResponse",
    "NVIDIAProvider",
    "OllamaProvider",
    "OpenAIProvider",
    "OpenRouterProvider",
    "ProviderAuthError",
    "ProviderChain",
    "ProviderError",
    "ProviderRateLimitError",
    "ProviderUnavailableError",
    "QwenProvider",
    "RateLimiter",
    "availability_message",
    "classify_failure",
]

ALL_ADAPTERS = (
    OpenAIProvider,
    AnthropicProvider,
    DeepSeekProvider,
    NVIDIAProvider,
    GLMProvider,
    KimiProvider,
    QwenProvider,
    MistralProvider,
    OpenRouterProvider,
    GoogleProvider,
    GroqProvider,
    AntLingProvider,
    OllamaProvider,
    CustomOpenAIProvider,
)
