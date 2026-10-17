"""Shared pytest fixtures for Jade tests."""
from __future__ import annotations

import sqlite3

import pytest

from jade.config import JadeConfig
from jade.database.connection import init_schema
from jade.data.providers.base import DataProvider


class FakeProvider(DataProvider):
    name = "fake"

    def get_quote(self, symbol: str) -> dict:
        return {
            "symbol": symbol,
            "price": 100.0,
            "previous_close": 90.0,
            "currency": "USD",
            "source": "fake",
        }

    def get_history(self, symbol: str, period: str = "1mo") -> list[dict]:
        # 20 rows; the final day's volume is an anomaly vs the baseline of 1000.
        rows = [
            {"symbol": symbol, "timestamp": f"2024-01-{i:02d} 00:00:00",
             "open": 90, "high": 95, "low": 88, "close": 92, "volume": 1000, "source": "fake"}
            for i in range(1, 21)
        ]
        rows[-1]["volume"] = 5000
        return rows

    def get_options(self, symbol: str) -> dict:
        return {"symbol": symbol, "expirations": [], "chain": {"calls": [], "puts": []}}


@pytest.fixture
def conn():
    c = sqlite3.connect(":memory:", check_same_thread=False)
    c.row_factory = sqlite3.Row
    init_schema(c)
    yield c
    c.close()


@pytest.fixture
def provider():
    return FakeProvider()


@pytest.fixture
def config(tmp_path):
    cfg = JadeConfig.load()
    cfg.db_path = str(tmp_path / "test.db")
    return cfg
