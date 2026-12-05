"""Tests for KeyManager resolution order and encrypted fallback storage."""
from __future__ import annotations

from unittest.mock import patch

import keyring
import pytest


@pytest.fixture
def store_dir(tmp_path):
    return tmp_path / "jade"


def test_environment_takes_priority(store_dir, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "env-secret")
    from jade.security.keys import KeyManager

    manager = KeyManager(config_dir=store_dir)
    with patch("keyring.get_password", return_value="keyring-secret"):
        assert manager.get("OPENAI_API_KEY") == "env-secret"


def test_keyring_fallback(store_dir, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    from jade.security.keys import KeyManager

    manager = KeyManager(config_dir=store_dir)
    with patch("keyring.get_password", return_value="keyring-secret"):
        assert manager.get("OPENAI_API_KEY") == "keyring-secret"


def test_encrypted_file_fallback_when_no_keyring(store_dir, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("JADE_KEYSTORE_PASSPHRASE", "random-master-passphrase")
    from jade.security.keys import KeyManager

    manager = KeyManager(config_dir=store_dir)
    with patch("keyring.get_password", side_effect=keyring.errors.NoKeyringError):
        with patch("keyring.set_password", side_effect=keyring.errors.NoKeyringError):
            assert manager.set("OPENAI_API_KEY", "file-secret") == "file"
            assert manager.get("OPENAI_API_KEY") == "file-secret"

    raw = manager.keystore_path.read_bytes()
    assert b"file-secret" not in raw


def test_set_prefers_keyring(store_dir):
    from jade.security.keys import KeyManager

    manager = KeyManager(config_dir=store_dir)
    with patch("keyring.set_password") as setter:
        assert manager.set("ALPHA_VANTAGE_API_KEY", "abc") == "keyring"
    setter.assert_called_once_with("jade", "ALPHA_VANTAGE_API_KEY", "abc")
    assert not manager.keystore_path.exists()


def test_missing_master_passphrase_does_not_break_reads(store_dir, monkeypatch):
    monkeypatch.delenv("JADE_KEYSTORE_PASSPHRASE", raising=False)
    from jade.security.keys import KeyManager, KeyStoreError

    manager = KeyManager(config_dir=store_dir)
    store_dir.mkdir(parents=True, exist_ok=True)
    manager.keystore_path.write_bytes(b"x" * 40)
    with patch("keyring.get_password", side_effect=keyring.errors.NoKeyringError), \
         patch("keyring.set_password", side_effect=keyring.errors.NoKeyringError):
        assert manager.get("OPENAI_API_KEY") is None
        with pytest.raises(KeyStoreError, match="master passphrase"):
            manager.set("OPENAI_API_KEY", "a-secret")


def test_list_keys_never_returns_values(store_dir, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "env-secret")
    from jade.security.keys import KeyManager

    manager = KeyManager(config_dir=store_dir)
    with patch("keyring.get_password", return_value=None):
        keys = manager.list_keys()
    assert "OPENAI_API_KEY" in keys
    assert "env-secret" not in keys


def test_invalid_name_rejected(store_dir):
    from jade.security.keys import KeyManager

    manager = KeyManager(config_dir=store_dir)
    with pytest.raises(ValueError):
        manager.get("not a valid name")


def test_delete_removes_stored_secret(store_dir, monkeypatch):
    monkeypatch.setenv("JADE_KEYSTORE_PASSPHRASE", "random-master-passphrase")
    from jade.security.keys import KeyManager

    manager = KeyManager(config_dir=store_dir)
    with patch("keyring.get_password", side_effect=keyring.errors.NoKeyringError):
        with patch("keyring.set_password", side_effect=keyring.errors.NoKeyringError):
            manager.set("DISCORD_WEBHOOK_URL", "https://discord.com/webhook")
            manager.delete("DISCORD_WEBHOOK_URL")
            assert manager.get("DISCORD_WEBHOOK_URL") is None


def test_supported_keys_include_openai():
    from jade.security.keys import SUPPORTED_KEYS

    assert "OPENAI_API_KEY" in SUPPORTED_KEYS
    assert "ALPHA_VANTAGE_API_KEY" in SUPPORTED_KEYS
