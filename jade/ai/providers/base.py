"""Model provider interface shared by every adapter.

All network-facing providers use :class:`SecureSession` by default, so an
adapter cannot be tricked into sending an API key to a lookalike host. Tests may
inject a session explicitly; production code does not.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from urllib.parse import urlsplit

from ...network.secure import SecureSession
from ..errors import Availability, ProviderUnavailableError


@dataclass(frozen=True)
class ModelResponse:
    """Normalized output of a single model call."""

    text: str
    cost: float
    model: str


def build_messages(prompt: str, system: str | None = None) -> list[dict[str, str]]:
    """Build OpenAI-style messages from a prompt and optional system text."""
    messages: list[dict[str, str]] = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    return messages


class ModelProvider(ABC):
    """Abstract base class for a text-generation provider."""

    name: str = "base"
    allowed_host: str = ""
    default_model: str = ""
    default_rate_limit: int = 60
    requires_key: bool = True

    def __init__(
        self,
        api_key: str = "",
        model: str | None = None,
        session=None,
        allowed_hosts: list[str] | None = None,
        timeout: float = 120.0,
    ):
        self.api_key = api_key
        self.model = model or self.default_model
        self.timeout = timeout
        if session is None:
            hosts = allowed_hosts
            if hosts is None:
                hosts = [self.allowed_host] if self.allowed_host else []
            session = SecureSession(allowed_hosts=hosts)
        self.session = session

    @property
    def configured(self) -> bool:
        return bool(self.api_key) or not self.requires_key

    @property
    def availability(self) -> Availability:
        return Availability.AVAILABLE if self.configured else Availability.NOT_CONFIGURED

    def require_configuration(self) -> None:
        """Raise a classified error when the provider lacks credentials."""
        if not self.configured:
            raise ProviderUnavailableError(
                f"{self.name} is not configured: set its API key.",
                availability=Availability.NOT_CONFIGURED,
            )

    @abstractmethod
    def generate(self, prompt: str, system: str | None = None) -> ModelResponse:
        """Generate a text response for *prompt*."""

    def __repr__(self) -> str:
        return f"{type(self).__name__}(name={self.name!r}, model={self.model!r})"


def host_from_url(url: str) -> str:
    """Extract a hostname from a configured base URL."""
    return urlsplit(url).hostname or ""
