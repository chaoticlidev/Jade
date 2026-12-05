"""Exception types and availability states for AI providers.

Authentication failures are deliberately distinct from transient failures: the
chain never falls back on an invalid key, because silently using a different
provider would hide a configuration error from the user.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Availability(str, Enum):
    """Why a provider can or cannot serve a request."""

    AVAILABLE = "available"
    NOT_CONFIGURED = "not_configured"
    NETWORK_UNAVAILABLE = "network_unavailable"
    TEMPORARILY_UNAVAILABLE = "temporarily_unavailable"
    AUTH_INVALID = "auth_invalid"


AVAILABILITY_MESSAGES = {
    Availability.AVAILABLE: "Provider is available.",
    Availability.NOT_CONFIGURED: "Provider is not configured. Add an API key in settings.",
    Availability.NETWORK_UNAVAILABLE: "Network unavailable. Check your connection and try again.",
    Availability.TEMPORARILY_UNAVAILABLE: "Provider is temporarily unavailable. Try again later.",
    Availability.AUTH_INVALID: "Provider rejected the API key. Check the credential.",
}


def availability_message(availability: Availability) -> str:
    """Return the user-facing message for an availability state."""
    return AVAILABILITY_MESSAGES.get(availability, AVAILABILITY_MESSAGES[Availability.AVAILABLE])


class ProviderError(Exception):
    """Base class for all AI provider failures."""


class ProviderAuthError(ProviderError):
    """Credentials were rejected (HTTP 401/403). Must not trigger fallback."""


class ProviderRateLimitError(ProviderError):
    """A provider or budget limit blocked the request."""

    def __init__(
        self,
        message: str = "Provider rate limit reached.",
        availability: Availability = Availability.TEMPORARILY_UNAVAILABLE,
        retry_after: float | None = None,
    ):
        super().__init__(message)
        self.message = message
        self.availability = availability
        self.retry_after = retry_after


class ProviderUnavailableError(ProviderError):
    """A provider cannot serve the request right now."""

    def __init__(
        self,
        message: str = "Provider unavailable.",
        availability: Availability = Availability.TEMPORARILY_UNAVAILABLE,
    ):
        super().__init__(message)
        self.message = message
        self.availability = availability


@dataclass(frozen=True)
class Attempt:
    """One recorded provider attempt, stored on total failure."""

    provider: str
    error: str
    message: str
    availability: Availability


class AllProvidersUnavailable(ProviderError):
    """Raised after every configured provider has failed."""

    def __init__(self, attempts: list[Attempt]):
        self.attempts = list(attempts)
        super().__init__(
            f"All AI providers are unavailable after {len(self.attempts)} attempt(s)."
        )
