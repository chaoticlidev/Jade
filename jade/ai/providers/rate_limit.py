"""In-memory rolling-window rate limiter for model providers."""
from __future__ import annotations

import time
from collections import defaultdict, deque

from ..errors import ProviderRateLimitError

DEFAULT_RATE_LIMITS: dict[str, int] = {
    "openai": 60,
    "groq": 30,
    "anthropic": 60,
    "openrouter": 60,
    "deepseek": 60,
    "nvidia": 60,
    "glm": 60,
    "kimi": 60,
    "qwen": 60,
    "mistral": 60,
    "google": 60,
    "ant_ling": 60,
    "ollama": 600,
    "custom": 60,
}

DEFAULT_LIMIT = 60


class RateLimiter:
    """Allow at most *limit* calls per provider in a rolling 60-second window."""

    def __init__(
        self,
        limits: dict[str, int] | None = None,
        window_seconds: int = 60,
        now=None,
    ):
        self.limits = dict(DEFAULT_RATE_LIMITS)
        if limits:
            self.limits.update({key: int(value) for key, value in limits.items()})
        self.window_seconds = window_seconds
        self._now = now or time.monotonic
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def limit_for(self, provider: str) -> int:
        return self.limits.get(provider, DEFAULT_LIMIT)

    def _prune(self, provider: str) -> deque[float]:
        hits = self._hits[provider]
        cutoff = self._now() - self.window_seconds
        while hits and hits[0] <= cutoff:
            hits.popleft()
        return hits

    def retry_after(self, provider: str) -> float:
        """Seconds until the oldest hit leaves the window."""
        hits = self._prune(provider)
        if len(hits) < self.limit_for(provider):
            return 0.0
        return max(0.0, hits[0] + self.window_seconds - self._now())

    def check(self, provider: str) -> None:
        """Raise when the provider has no remaining calls in the window."""
        limit = self.limit_for(provider)
        hits = self._prune(provider)
        if len(hits) >= limit:
            raise ProviderRateLimitError(
                f"Rate limit reached for {provider}: {limit} calls per "
                f"{self.window_seconds}s.",
                retry_after=self.retry_after(provider),
            )

    def record(self, provider: str) -> None:
        self._hits[provider].append(self._now())

    def consume(self, provider: str) -> None:
        """Check the limit and reserve one call."""
        self.check(provider)
        self.record(provider)
