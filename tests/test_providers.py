"""Tests for data providers and caching."""
from __future__ import annotations


def test_provider_manager_fallback():
    from jade.data.providers.base import DataProvider, ProviderManager

    class P1(DataProvider):
        name = "p1"

        def get_quote(self, symbol):
            raise RuntimeError("down")

        def get_history(self, symbol, period="1mo"):
            return []

        def get_options(self, symbol):
            return {}

    class P2(DataProvider):
        name = "p2"

        def get_quote(self, symbol):
            return {"symbol": symbol, "price": 5.0}

        def get_history(self, symbol, period="1mo"):
            return []

        def get_options(self, symbol):
            return {}

    mgr = ProviderManager([P1(), P2()])
    assert mgr.get_quote("X")["price"] == 5.0


def test_cache_ttl(tmp_path):
    from jade.data import DataCache

    cache = DataCache(ttl_seconds=0, cache_file=str(tmp_path / "c.json"))
    cache.put("k", "v")
    assert cache.get("k") is None  # already expired (ttl=0)
