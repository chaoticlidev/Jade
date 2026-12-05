"""Tests for two-source exchange-rate lookup and caching."""
from __future__ import annotations

import pytest

from jade.currency import CurrencyError, CurrencyManager
from jade.network.secure import SecureSession


class FakeResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, primary=None, fallback=None):
        self.primary = primary or FakeResponse({"rate": 0.9})
        self.fallback = fallback or FakeResponse({"rates": {"EUR": 0.92}})
        self.calls: list[str] = []

    def get(self, url, **kwargs):
        self.calls.append(url)
        if "frankfurter" in url:
            if isinstance(self.primary, Exception):
                raise self.primary
            return self.primary
        if isinstance(self.fallback, Exception):
            raise self.fallback
        return self.fallback


def test_convert_uses_primary_and_caches():
    session = FakeSession()
    clock = [1000.0]
    manager = CurrencyManager(session=session, now=lambda: clock[0])
    assert manager.convert(100, "USD", "EUR")["converted"] == 90.0
    assert manager.convert(50, "USD", "EUR")["converted"] == 45.0
    assert len(session.calls) == 1
    assert "frankfurter" in session.calls[0]


def test_cache_expires_after_one_hour():
    session = FakeSession()
    clock = [1000.0]
    manager = CurrencyManager(session=session, now=lambda: clock[0])
    manager.rate("USD", "EUR")
    clock[0] += 3599
    manager.rate("USD", "EUR")
    assert len(session.calls) == 1
    clock[0] += 2
    manager.rate("USD", "EUR")
    assert len(session.calls) == 2


def test_falls_back_when_primary_fails():
    session = FakeSession(primary=RuntimeError("offline"))
    manager = CurrencyManager(session=session)
    assert manager.rate("USD", "EUR") == pytest.approx(0.92)
    assert len(session.calls) == 2


def test_both_sources_fail_raises_currency_error():
    session = FakeSession(primary=RuntimeError("down"), fallback=RuntimeError("down"))
    with pytest.raises(CurrencyError):
        CurrencyManager(session=session).rate("USD", "EUR")


def test_same_currency_needs_no_network():
    session = FakeSession()
    manager = CurrencyManager(session=session)
    assert manager.rate("USD", "USD") == 1.0
    assert session.calls == []


def test_invalid_code_rejected():
    with pytest.raises(CurrencyError):
        CurrencyManager(session=FakeSession()).rate("US", "EUR")


def test_default_session_is_secure_and_allows_both_hosts():
    manager = CurrencyManager()
    assert isinstance(manager.session, SecureSession)
    assert "api.frankfurter.dev" in manager.session.allowed_hosts
    assert "api.exchangerate.fun" in manager.session.allowed_hosts


def test_cache_file_persists_rates(tmp_path):
    clock = [1000.0]
    cache_path = tmp_path / "fx.json"
    first = CurrencyManager(session=FakeSession(), cache_file=cache_path, now=lambda: clock[0])
    first.rate("USD", "EUR")
    second = CurrencyManager(session=FakeSession(), cache_file=cache_path, now=lambda: clock[0])
    assert second.rate("USD", "EUR") == 0.9
