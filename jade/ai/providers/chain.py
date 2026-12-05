"""Provider orchestration with cooldowns, fallback, and cost accounting."""
from __future__ import annotations

import time
from dataclasses import dataclass

from ..errors import (
    AllProvidersUnavailable,
    Attempt,
    Availability,
    ProviderAuthError,
    ProviderError,
)
from .availability import classify_failure
from .base import ModelProvider, ModelResponse
from .cost import CostTracker
from .rate_limit import RateLimiter

# Fixed cooldown schedule index by consecutive failures. Longer waits after
# repeated failures avoid hammering a provider that is having a bad hour.
BACKOFF_SCHEDULE = (30, 40, 50, 60, 120)


@dataclass(frozen=True)
class ChainResult:
    """Successful generation plus the attempts that preceded it."""

    response: ModelResponse
    provider: str
    attempts: list[Attempt]


class ProviderChain:
    """Try providers in order with in-memory cooldown state.

    Authentication errors abort the chain immediately: falling back on a bad
    credential would hide a fixable configuration problem. Other failures
    place the provider in cooldown and move to the next one.
    """

    def __init__(
        self,
        providers: list[ModelProvider],
        rate_limiter: RateLimiter | None = None,
        cost_tracker: CostTracker | None = None,
        sleep=None,
        now=None,
    ):
        self.providers = list(providers)
        self.rate_limiter = rate_limiter or RateLimiter()
        self.cost_tracker = cost_tracker
        self._sleep = sleep or time.sleep
        self._now = now or time.monotonic
        self._cooldowns: dict[str, float] = {}
        self._failures: dict[str, int] = {}

    def cooldown_remaining(self, provider: str) -> float:
        return max(0.0, self._cooldowns.get(provider, 0.0) - self._now())

    def _start_cooldown(self, provider: str) -> None:
        failures = self._failures.get(provider, 0)
        delay = BACKOFF_SCHEDULE[min(failures, len(BACKOFF_SCHEDULE) - 1)]
        self._failures[provider] = failures + 1
        self._cooldowns[provider] = self._now() + delay

    def _clear(self, provider: str) -> None:
        self._failures.pop(provider, None)
        self._cooldowns.pop(provider, None)

    def generate(self, prompt: str, system: str | None = None) -> ChainResult:
        """Generate a response, falling back across providers as needed."""
        if self.cost_tracker is not None:
            self.cost_tracker.check_limit()

        attempts: list[Attempt] = []
        for provider in self.providers:
            name = provider.name
            if self.cooldown_remaining(name) > 0:
                attempts.append(
                    Attempt(name, "Cooldown", "Provider is cooling down.",
                            Availability.TEMPORARILY_UNAVAILABLE)
                )
                continue

            try:
                self.rate_limiter.consume(name)
                response = provider.generate(prompt, system)
            except ProviderAuthError as exc:
                attempts.append(
                    Attempt(name, type(exc).__name__, str(exc), Availability.AUTH_INVALID)
                )
                raise
            except ProviderError as exc:
                availability = classify_failure(exc)
                attempts.append(Attempt(name, type(exc).__name__, str(exc), availability))
                self._start_cooldown(name)
                continue
            except Exception as exc:  # noqa: BLE001 - normalize third-party errors
                availability = classify_failure(exc)
                attempts.append(Attempt(name, type(exc).__name__, str(exc), availability))
                self._start_cooldown(name)
                continue

            self._clear(name)
            if self.cost_tracker is not None:
                self.cost_tracker.record(response.cost)
            return ChainResult(response=response, provider=name, attempts=attempts)

        raise AllProvidersUnavailable(attempts)

    def wait_for(self, provider: str) -> None:
        """Sleep for the remaining cooldown, primarily for manual retries."""
        remaining = self.cooldown_remaining(provider)
        if remaining > 0:
            self._sleep(remaining)
