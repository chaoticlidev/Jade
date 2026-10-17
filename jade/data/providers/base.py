"""Data provider base interface and manager."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional


class DataProvider(ABC):
    """Interface every market-data provider must implement."""

    name: str = "base"

    @abstractmethod
    def get_quote(self, symbol: str) -> dict:
        """Return a dict with at least: symbol, price, previous_close, currency."""

    @abstractmethod
    def get_history(self, symbol: str, period: str = "1mo") -> list[dict]:
        """Return a list of OHLCV dicts (oldest first)."""

    @abstractmethod
    def get_options(self, symbol: str) -> dict:
        """Return a dict with 'expirations' and 'chain' (calls/puts)."""


class ProviderManager:
    """Fallback chain: tries providers in order, then cached data, then error."""

    def __init__(self, providers: list[DataProvider], cache=None):
        self.providers = providers
        self.cache = cache

    def _try_chain(self, method: str, symbol: str, *args, **kwargs):
        last_err: Optional[Exception] = None
        for provider in self.providers:
            try:
                result = getattr(provider, method)(symbol, *args, **kwargs)
                if result:
                    if self.cache is not None:
                        self.cache.put(f"{method}:{symbol}", result)
                    return result
            except Exception as exc:  # noqa: BLE001
                last_err = exc
        if self.cache is not None:
            cached = self.cache.get(f"{method}:{symbol}")
            if cached is not None:
                return cached
        if last_err:
            raise last_err
        return {}

    def get_quote(self, symbol: str) -> dict:
        return self._try_chain("get_quote", symbol)

    def get_history(self, symbol: str, period: str = "1mo") -> list[dict]:
        return self._try_chain("get_history", symbol, period)

    def get_options(self, symbol: str) -> dict:
        return self._try_chain("get_options", symbol)
