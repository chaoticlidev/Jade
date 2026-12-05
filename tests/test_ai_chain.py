"""Tests for provider fallback, cooldowns, and the Phase 1 exit criteria."""
from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest

from jade.ai.errors import (
    AllProvidersUnavailable,
    Availability,
    ProviderAuthError,
    ProviderRateLimitError,
    ProviderUnavailableError,
)
from jade.ai.providers import (
    BACKOFF_SCHEDULE,
    CostTracker,
    ModelProvider,
    ModelResponse,
    ProviderChain,
    RateLimiter,
)


class FakeProvider(ModelProvider):
    """Deterministic provider used to exercise the chain."""

    def __init__(self, name, response=None, error=None):
        super().__init__(api_key="key", session=MagicMock())
        self.name = name
        self.model = "fake"
        self._response = response
        self._error = error
        self.calls = 0

    def generate(self, prompt, system=None):
        self.calls += 1
        if self._error is not None:
            raise self._error
        assert self._response is not None
        return self._response


def _response(text="hello"):
    return ModelResponse(text=text, cost=0.01, model="fake")


def test_success_returns_chain_result():
    first = FakeProvider("openai", response=_response())
    chain = ProviderChain([first], now=lambda: 0.0)
    result = chain.generate("hi")
    assert result.response.text == "hello"
    assert result.provider == "openai"
    assert result.attempts == []


def test_auth_error_does_not_fallback():
    bad = FakeProvider("openrouter", error=ProviderAuthError("invalid key"))
    fallback = FakeProvider("custom", response=_response())
    chain = ProviderChain([bad, fallback], now=lambda: 0.0)

    with pytest.raises(ProviderAuthError):
        chain.generate("hi")
    assert bad.calls == 1
    assert fallback.calls == 0


def test_429_triggers_cooldown_and_falls_back_to_custom(tmp_path):
    clock = [100.0]
    limited = FakeProvider("openrouter", error=ProviderRateLimitError("forced 429"))
    custom = FakeProvider("custom", response=_response("from custom"))
    tracker = CostTracker(
        tmp_path / "costs.json",
        now=lambda: datetime(2026, 6, 1, tzinfo=timezone.utc),
    )
    chain = ProviderChain(
        [limited, custom],
        cost_tracker=tracker,
        now=lambda: clock[0],
    )

    result = chain.generate("hi")
    assert result.provider == "custom"
    assert result.response.text == "from custom"
    assert chain.cooldown_remaining("openrouter") == pytest.approx(BACKOFF_SCHEDULE[0])


def test_backoff_schedule_advances_per_consecutive_failure():
    clock = [0.0]
    failing = FakeProvider("openai", error=ProviderUnavailableError("down"))
    chain = ProviderChain([failing], now=lambda: clock[0])
    for expected in BACKOFF_SCHEDULE:
        with pytest.raises(AllProvidersUnavailable):
            chain.generate("hi")
        assert chain.cooldown_remaining("openai") == pytest.approx(expected)
        clock[0] += expected + 1
    # The schedule caps at the final value.
    with pytest.raises(AllProvidersUnavailable):
        chain.generate("hi")
    assert chain.cooldown_remaining("openai") == pytest.approx(BACKOFF_SCHEDULE[-1])


def test_all_providers_fail_records_attempts():
    first = FakeProvider("openai", error=ProviderUnavailableError("down"))
    second = FakeProvider("ollama", error=ProviderUnavailableError("offline"))
    chain = ProviderChain([first, second], now=lambda: 0.0)

    with pytest.raises(AllProvidersUnavailable) as exc:
        chain.generate("hi")
    assert [attempt.provider for attempt in exc.value.attempts] == ["openai", "ollama"]
    assert all(attempt.error for attempt in exc.value.attempts)


def test_monthly_limit_blocks_before_any_provider_call(tmp_path):
    now = datetime(2026, 5, 1, tzinfo=timezone.utc)
    tracker = CostTracker(
        tmp_path / "costs.json", monthly_limit=0.01, now=lambda: now
    )
    tracker.record(0.01)
    provider = FakeProvider("openai", response=_response())
    chain = ProviderChain([provider], cost_tracker=tracker, now=lambda: 0.0)

    with pytest.raises(ProviderRateLimitError) as exc:
        chain.generate("hi")
    assert "Monthly cost limit" in str(exc.value)
    assert exc.value.availability == Availability.TEMPORARILY_UNAVAILABLE
    assert provider.calls == 0


def test_rate_limiter_blocks_provider_without_hitting_it():
    provider = FakeProvider("openai", response=_response())
    limiter = RateLimiter(limits={"openai": 0})
    chain = ProviderChain([provider], rate_limiter=limiter, now=lambda: 0.0)
    with pytest.raises(AllProvidersUnavailable):
        chain.generate("hi")
    assert provider.calls == 0
