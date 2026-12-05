"""AI helpers: local Ollama client and the model provider chain."""
from __future__ import annotations

from . import providers
from .assistant import AVAILABILITY_LABELS, Assistant, AssistantResult
from .errors import (
    AllProvidersUnavailable,
    Attempt,
    Availability,
    ProviderAuthError,
    ProviderError,
    ProviderRateLimitError,
    ProviderUnavailableError,
    availability_message,
)
from .guardrails import AIGuardrails, GuardrailDecision
from .insights import Insights
from .ollama import OllamaClient
from .providers import (
    ChainResult,
    CostTracker,
    ModelProvider,
    ModelResponse,
    ProviderChain,
    RateLimiter,
    classify_failure,
)
from .queries import NLQueries
from .tool_validator import ToolResult, ToolValidationError, ToolValidator
from .tools import TOOL_REGISTRY, ToolParameter, ToolSpec, registered_tool_names

__all__ = [
    "AIGuardrails",
    "AllProvidersUnavailable",
    "Assistant",
    "AssistantResult",
    "AVAILABILITY_LABELS",
    "Attempt",
    "Availability",
    "ChainResult",
    "GuardrailDecision",
    "TOOL_REGISTRY",
    "CostTracker",
    "Insights",
    "ModelProvider",
    "ModelResponse",
    "NLQueries",
    "OllamaClient",
    "ProviderAuthError",
    "ProviderChain",
    "ProviderError",
    "ProviderRateLimitError",
    "ProviderUnavailableError",
    "RateLimiter",
    "ToolParameter",
    "ToolResult",
    "ToolSpec",
    "ToolValidationError",
    "ToolValidator",
    "availability_message",
    "classify_failure",
    "providers",
    "registered_tool_names",
]
