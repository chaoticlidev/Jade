"""Tests for configuration loading."""
from __future__ import annotations

import os


def test_default_config():
    from jade.config import JadeConfig

    cfg = JadeConfig.load()
    assert cfg.primary_provider in ("yfinance", "alpha_vantage")
    assert cfg.base_currency == "USD"


def test_env_override(monkeypatch):
    from jade.config import JadeConfig

    monkeypatch.setenv("JADE_DB_PATH", "/tmp/x.db")
    monkeypatch.setenv("ALPHA_VANTAGE_API_KEY", "KEY123")
    cfg = JadeConfig.load()
    assert cfg.resolved_db_path() == "/tmp/x.db"
    assert cfg.alpha_vantage_api_key == "KEY123"
    assert "ALPHA_VANTAGE_API_KEY is not set" not in cfg.validate()
