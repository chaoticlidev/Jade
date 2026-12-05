"""Tests for AI provider exceptions and availability messages."""
from __future__ import annotations

import pytest

from jade.ai.errors import (
    AllProvidersUnavailable,
    Attempt,
    Availability,
    ProviderAuthError,
    ProviderError,
    ProviderRateLimitError,
    ProviderUnavailableError,
    availability_message,
)


def test_provider_exceptions_share_base():
    for error in (
        ProviderAuthError(),
        ProviderRateLimitError(),
        ProviderUnavailableError(),
        AllProvidersUnavailable([]),
    ):
        assert isinstance(error, ProviderError)


def test_attempt_is_immutable():
    attempt = Attempt("openai", "ProviderAuthError", "bad key", Availability.AUTH_INVALID)
    with pytest.raises(Exception):
        attempt.provider = "other"


def test_all_providers_unavailable_keeps_attempts():
    attempts = [Attempt("openrouter", "Error", "429", Availability.TEMPORARILY_UNAVAILABLE)]
    error = AllProvidersUnavailable(attempts)
    assert error.attempts == attempts
    assert "1 attempt" in str(error)


def test_rate_limit_error_carries_classification():
    error = ProviderRateLimitError("slow down", retry_after=12.5)
    assert error.message == "slow down"
    assert error.availability == Availability.TEMPORARILY_UNAVAILABLE
    assert error.retry_after == 12.5


def test_availability_messages_are_distinct():
    messages = {state: availability_message(state) for state in Availability}
    assert len(set(messages.values())) == len(Availability)
    assert "not configured" in messages[Availability.NOT_CONFIGURED].lower()
    assert "network" in messages[Availability.NETWORK_UNAVAILABLE].lower()
