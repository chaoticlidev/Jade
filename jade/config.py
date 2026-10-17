"""Configuration management for Jade.

Loads ``~/.jade/config.toml`` (or ``JADE_CONFIG`` path) merged with environment
variables. Environment variables take precedence over the TOML file.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

try:
    import tomllib as _toml  # Python 3.11+
except ModuleNotFoundError:  # pragma: no cover
    import tomli as _toml  # type: ignore


def _expand(value: str) -> str:
    return os.path.expanduser(os.path.expandvars(value))


@dataclass
class JadeConfig:
    db_path: str = "~/.jade/jade.db"
    db_passphrase: str = ""
    primary_provider: str = "yfinance"
    alpha_vantage_api_key: str = ""
    cache_ttl_seconds: int = 300
    default_portfolio: str = "default"
    base_currency: str = "USD"
    alerts_enabled: bool = False
    alerts_interval_minutes: int = 15
    alert_channels: list[str] = field(default_factory=lambda: ["terminal"])
    default_category: str = "Uncategorized"
    timezone: str = ""
    currency_symbol: str = "$"

    @classmethod
    def load(cls, path: str | None = None) -> "JadeConfig":
        data: dict[str, Any] = {}
        cfg_path = path or os.getenv("JADE_CONFIG")
        if cfg_path and os.path.exists(cfg_path):
            with open(cfg_path, "rb") as fh:
                data = _toml.load(fh)
        elif path is None:
            default = Path(_expand("~/.jade/config.toml"))
            if default.exists():
                with open(default, "rb") as fh:
                    data = _toml.load(fh)

        db = data.get("database", {})
        prov = data.get("providers", {})
        port = data.get("portfolio", {})
        al = data.get("alerts", {})
        bud = data.get("budget", {})
        disp = data.get("display", {})

        cfg = cls(
            db_path=os.getenv("JADE_DB_PATH", db.get("path", cls.db_path)),
            db_passphrase=os.getenv("JADE_DB_PASSPHRASE", db.get("passphrase", "")),
            primary_provider=prov.get("primary", cls.primary_provider),
            alpha_vantage_api_key=os.getenv(
                "ALPHA_VANTAGE_API_KEY", prov.get("alpha_vantage_api_key", "")
            ),
            cache_ttl_seconds=int(prov.get("cache_ttl_seconds", cls.cache_ttl_seconds)),
            default_portfolio=port.get("default_name", cls.default_portfolio),
            base_currency=port.get("base_currency", cls.base_currency),
            alerts_enabled=bool(al.get("enabled", cls.alerts_enabled)),
            alerts_interval_minutes=int(
                al.get("check_interval_minutes", cls.alerts_interval_minutes)
            ),
            alert_channels=al.get("channels", ["terminal"]),
            default_category=bud.get("default_category", cls.default_category),
            timezone=os.getenv("JADE_DEFAULT_TIMEZONE", disp.get("timezone", "")),
            currency_symbol=os.getenv(
                "JADE_CURRENCY_SYMBOL", disp.get("currency_symbol", cls.currency_symbol)
            ),
        )
        return cfg

    def validate(self) -> list[str]:
        """Return a list of validation warnings (empty == OK)."""
        warnings: list[str] = []
        if self.primary_provider == "alpha_vantage" and not self.alpha_vantage_api_key:
            warnings.append(
                "Primary provider is 'alpha_vantage' but ALPHA_VANTAGE_API_KEY is not set."
            )
        return warnings

    def resolved_db_path(self) -> str:
        return _expand(self.db_path)
