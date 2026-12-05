"""Tests for TOML configuration file handling and the `jade config` CLI."""
from __future__ import annotations

import pytest


def test_defaults_include_security_and_network(tmp_path):
    from jade.config import load_config_document

    data = load_config_document(tmp_path / "missing.toml")
    assert "security" in data
    assert "network" in data
    assert data["network"]["enforce_https"] is True
    assert data["security"]["keyring_service"] == "jade"


def test_malformed_toml_has_clear_error(tmp_path):
    from jade.config import ConfigError, load_config_document

    path = tmp_path / "bad.toml"
    path.write_text("[security\nkey = ", encoding="utf-8")
    with pytest.raises(ConfigError, match="Malformed TOML") as exc:
        load_config_document(path)
    assert str(path) in str(exc.value)


def test_ensure_default_config_creates_and_preserves(tmp_path):
    from jade.config import ensure_default_config, load_config_document

    path = tmp_path / "config.toml"
    assert ensure_default_config(path) == path
    section = load_config_document(path)
    assert set(section["security"])

    path.write_text("[display]\ncurrency_symbol = 'EUR'\n", encoding="utf-8")
    ensure_default_config(path)
    assert "EUR" in path.read_text(encoding="utf-8")


def test_get_and_set_setting_apply_type_coercion(tmp_path):
    from jade.config import (
        ConfigError,
        get_setting,
        load_config_document,
        set_setting,
        write_config_document,
    )

    path = tmp_path / "config.toml"
    data = load_config_document(path)
    set_setting(data, "network.enforce_https", "false")
    set_setting(data, "network.timeout_seconds", "45")
    set_setting(data, "network.allowed_hosts", "a.test,b.test")
    write_config_document(path, data)

    reloaded = load_config_document(path)
    assert get_setting(reloaded, "network.enforce_https") is False
    assert get_setting(reloaded, "network.timeout_seconds") == 45
    assert get_setting(reloaded, "network.allowed_hosts") == ["a.test", "b.test"]
    with pytest.raises(ConfigError):
        get_setting(reloaded, "missing.key")


def test_cli_config_init_get_and_set(tmp_path, capsys):
    from jade.main import main

    path = tmp_path / "config.toml"
    assert main(["config", "--path", str(path), "--init"]) == 0
    assert path.exists()
    assert "[security]" in path.read_text(encoding="utf-8")
    assert "[network]" in path.read_text(encoding="utf-8")

    assert main(["config", "--path", str(path), "--set", "network.enforce_https", "false"]) == 0
    capsys.readouterr()
    assert main(["config", "--path", str(path), "--get", "network.enforce_https"]) == 0
    assert "False" in capsys.readouterr().out


def test_cli_config_malformed_returns_error_code(tmp_path):
    from jade.main import main

    path = tmp_path / "bad.toml"
    path.write_text("[[[", encoding="utf-8")
    assert main(["config", "--path", str(path), "--get", "network.enforce_https"]) == 2
