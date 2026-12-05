"""Configuration management for Jade.

Loads ``~/.jade/config.toml`` (or ``JADE_CONFIG``) merged with built-in
defaults. Environment variables take precedence over TOML values. Malformed
TOML raises :class:`ConfigError` with the offending path so ``jade config`` can
report it clearly.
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

try:
    import tomli_w as _toml_write
except ModuleNotFoundError:  # pragma: no cover
    _toml_write = None  # type: ignore


class ConfigError(Exception):
    """Raised for unreadable, malformed, or invalid configuration."""


DEFAULT_ALLOWED_HOSTS: tuple[str, ...] = (
    "query1.finance.yahoo.com",
    "query2.finance.yahoo.com",
    "query3.finance.yahoo.com",
    "finance.yahoo.com",
    "www.alphavantage.co",
    "api.alphavantage.co",
    "api.telegram.org",
    "discord.com",
    "localhost",
    "127.0.0.1",
)

DEFAULT_CONFIG: dict[str, Any] = {
    "database": {"path": "~/.jade/jade.db"},
    "providers": {
        "primary": "yfinance",
        "cache_ttl_seconds": 300,
    },
    "portfolio": {"default_name": "default", "base_currency": "USD"},
    "alerts": {"enabled": False, "check_interval_minutes": 15, "channels": ["terminal"]},
    "budget": {"default_category": "Uncategorized"},
    "display": {"timezone": "", "currency_symbol": "$"},
    "security": {
        "keystore_path": "~/.jade/keys.enc",
        "keyring_service": "jade",
        "encrypt_config": False,
    },
    "network": {
        "enforce_https": True,
        "allow_localhost_http": True,
        "allowed_hosts": list(DEFAULT_ALLOWED_HOSTS),
        "timeout_seconds": 30,
    },
    "ai": {
        "default_chain": ["openrouter", "openai", "ollama"],
        "provider": "openrouter",
        "model": "openai/gpt-4o-mini",
        "monthly_budget_usd": 10.0,
        "request_timeout_seconds": 120,
        "cost_path": "~/.jade/costs.json",
        "rate_limits": {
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
        },
    },
    "user": {"annual_income": 0.0},
    "currency": {
        "cache_path": "~/.jade/fx_cache.json",
        "cache_ttl_seconds": 3600,
        "timeout_seconds": 10,
    },
}


def _expand(value: str) -> str:
    return os.path.expanduser(os.path.expandvars(value))


def default_config_path() -> Path:
    """Return the effective config path, honouring ``JADE_CONFIG``."""
    return Path(_expand(os.getenv("JADE_CONFIG", "~/.jade/config.toml")))


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = {
        key: value.copy() if isinstance(value, dict) else value for key, value in base.items()
    }
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def load_config_document(path: str | Path | None = None) -> dict[str, Any]:
    """Load TOML settings merged over defaults, with clear parse errors."""
    cfg_path = Path(path) if path is not None else default_config_path()
    if not cfg_path.exists():
        return _deep_merge(DEFAULT_CONFIG, {})
    try:
        with open(cfg_path, "rb") as fh:
            data = _toml.load(fh)
    except OSError as exc:
        raise ConfigError(f"Unable to read config file {cfg_path}: {exc}") from exc
    except Exception as exc:
        raise ConfigError(f"Malformed TOML in {cfg_path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"Config file {cfg_path} must contain a TOML table.")
    return _deep_merge(DEFAULT_CONFIG, data)


def write_config_document(path: str | Path, data: dict[str, Any]) -> None:
    """Write settings as TOML, creating parent directories as needed."""
    if _toml_write is None:  # pragma: no cover
        raise ConfigError("tomli_w is required to write configuration files.")
    cfg_path = Path(path)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(_toml_write.dumps(data), encoding="utf-8")


def ensure_default_config(path: str | Path | None = None, force: bool = False) -> Path:
    """Create the config file with all defaults if it does not exist yet."""
    cfg_path = Path(path) if path is not None else default_config_path()
    if cfg_path.exists() and not force:
        return cfg_path
    write_config_document(cfg_path, DEFAULT_CONFIG)
    return cfg_path


def get_setting(data: dict[str, Any], dotted_key: str) -> Any:
    """Fetch a setting such as ``network.enforce_https``."""
    parts = dotted_key.split(".")
    if len(parts) < 2 or not all(parts):
        raise ConfigError("Setting keys must be in 'section.key' form.")
    node: Any = data
    for part in parts:
        if not isinstance(node, dict) or part not in node:
            raise ConfigError(f"Unknown setting: {dotted_key}")
        node = node[part]
    return node


def set_setting(data: dict[str, Any], dotted_key: str, raw_value: str) -> None:
    """Set a dotted key, coercing the value to the existing setting's type."""
    parts = dotted_key.split(".")
    if len(parts) < 2 or not all(parts):
        raise ConfigError("Setting keys must be in 'section.key' form.")
    node: Any = data
    for part in parts[:-1]:
        if not isinstance(node, dict) or part not in node:
            raise ConfigError(f"Unknown setting: {dotted_key}")
        node = node[part]
    if not isinstance(node, dict) or parts[-1] not in node:
        raise ConfigError(f"Unknown setting: {dotted_key}")
    current = node[parts[-1]]
    node[parts[-1]] = _coerce_value(raw_value, current)


def _coerce_value(raw_value: str, current: Any) -> Any:
    if isinstance(current, bool):
        lowered = raw_value.strip().lower()
        if lowered not in {"true", "false", "1", "0", "yes", "no"}:
            raise ConfigError(f"Expected a boolean, got {raw_value!r}")
        return lowered in {"true", "1", "yes"}
    if isinstance(current, int):
        try:
            return int(raw_value)
        except ValueError as exc:
            raise ConfigError(f"Expected an integer, got {raw_value!r}") from exc
    if isinstance(current, list):
        return [item.strip() for item in raw_value.split(",") if item.strip()]
    return raw_value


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
    keystore_path: str = "~/.jade/keys.enc"
    keyring_service: str = "jade"
    encrypt_config: bool = False
    enforce_https: bool = True
    allow_localhost_http: bool = True
    allowed_hosts: list[str] = field(default_factory=lambda: list(DEFAULT_ALLOWED_HOSTS))
    network_timeout_seconds: int = 30
    log_db_path: str = "~/.jade/logs.sqlite"
    ai_default_chain: list[str] = field(
        default_factory=lambda: ["openrouter", "openai", "ollama"]
    )
    ai_provider: str = "openrouter"
    ai_model: str = "openai/gpt-4o-mini"
    ai_monthly_budget_usd: float = 10.0
    ai_request_timeout_seconds: int = 120
    ai_cost_path: str = "~/.jade/costs.json"
    ai_rate_limits: dict[str, int] = field(default_factory=dict)
    fx_cache_path: str = "~/.jade/fx_cache.json"
    fx_cache_ttl_seconds: int = 3600
    fx_timeout_seconds: int = 10
    annual_income: float = 0.0

    @classmethod
    def load(cls, path: str | None = None) -> "JadeConfig":
        data = load_config_document(path)
        db = data["database"]
        prov = data["providers"]
        port = data["portfolio"]
        al = data["alerts"]
        bud = data["budget"]
        disp = data["display"]
        sec = data["security"]
        net = data["network"]
        ai = data["ai"]
        currency = data["currency"]
        user = data["user"]

        return cls(
            db_path=os.getenv("JADE_DB_PATH", db["path"]),
            db_passphrase=os.getenv("JADE_DB_PASSPHRASE", ""),
            primary_provider=prov["primary"],
            alpha_vantage_api_key=os.getenv("ALPHA_VANTAGE_API_KEY", ""),
            cache_ttl_seconds=int(prov["cache_ttl_seconds"]),
            default_portfolio=port["default_name"],
            base_currency=port["base_currency"],
            alerts_enabled=bool(al["enabled"]),
            alerts_interval_minutes=int(al["check_interval_minutes"]),
            alert_channels=list(al["channels"]),
            default_category=bud["default_category"],
            timezone=os.getenv("JADE_DEFAULT_TIMEZONE", disp["timezone"]),
            currency_symbol=os.getenv("JADE_CURRENCY_SYMBOL", disp["currency_symbol"]),
            keystore_path=sec["keystore_path"],
            keyring_service=sec["keyring_service"],
            encrypt_config=bool(sec["encrypt_config"]),
            enforce_https=bool(net["enforce_https"]),
            allow_localhost_http=bool(net["allow_localhost_http"]),
            allowed_hosts=list(net["allowed_hosts"]),
            network_timeout_seconds=int(net["timeout_seconds"]),
            log_db_path=os.getenv("JADE_LOG_DB", "~/.jade/logs.sqlite"),
            ai_default_chain=list(ai["default_chain"]),
            ai_provider=str(ai["provider"]),
            ai_model=str(ai["model"]),
            ai_monthly_budget_usd=float(ai["monthly_budget_usd"]),
            ai_request_timeout_seconds=int(ai["request_timeout_seconds"]),
            ai_cost_path=ai["cost_path"],
            ai_rate_limits={key: int(value) for key, value in ai["rate_limits"].items()},
            fx_cache_path=currency["cache_path"],
            fx_cache_ttl_seconds=int(currency["cache_ttl_seconds"]),
            fx_timeout_seconds=int(currency["timeout_seconds"]),
            annual_income=float(user["annual_income"]),
        )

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
