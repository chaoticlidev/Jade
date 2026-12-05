"""Tests for the 60-second rolling-window rate limiter."""
from __future__ import annotations

import pytest

from jade.ai.errors import ProviderRateLimitError
from jade.ai.providers import RateLimiter


def test_default_limits_include_openai_and_groq():
    limiter = RateLimiter()
    assert limiter.limit_for("openai") == 60
    assert limiter.limit_for("groq") == 30


def test_rolling_window_prunes_old_hits():
    clock = [0.0]
    limiter = RateLimiter(limits={"custom": 2}, now=lambda: clock[0])
    limiter.consume("custom")
    limiter.consume("custom")
    with pytest.raises(ProviderRateLimitError):
        limiter.consume("custom")

    clock[0] = 61.0
    limiter.consume("custom")  # old hits are outside the window
    assert limiter.retry_after("custom") == 0.0


def test_retry_after_reports_time_until_slot_opens():
    clock = [10.0]
    limiter = RateLimiter(limits={"custom": 1}, now=lambda: clock[0])
    limiter.consume("custom")
    assert limiter.retry_after("custom") == pytest.approx(60.0)


def test_limits_can_be_overridden():
    limiter = RateLimiter(limits={"openai": 1})
    assert limiter.limit_for("openai") == 1
    limiter.consume("openai")
    with pytest.raises(ProviderRateLimitError):
        limiter.consume("openai")
