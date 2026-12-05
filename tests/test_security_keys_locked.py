"""A locked encrypted key store must not break application startup."""
from __future__ import annotations

import json
from unittest.mock import patch

from jade.security.encryption import ConfigEncryptor
from jade.security.keys import KeyManager


def _locked_store(tmp_path, monkeypatch):
    manager = KeyManager(config_dir=tmp_path)
    encryptor = ConfigEncryptor("the-real-passphrase")
    manager.keystore_path.write_bytes(
        encryptor.encrypt_text(json.dumps({"OPENAI_API_KEY": "stored-secret"}))
    )
    monkeypatch.delenv("JADE_KEYSTORE_PASSPHRASE", raising=False)
    return manager


def test_get_returns_none_when_store_is_locked(tmp_path, monkeypatch):
    manager = _locked_store(tmp_path, monkeypatch)
    with patch("keyring.get_password", return_value=None):
        assert manager.get("OPENAI_API_KEY") is None


def test_list_keys_survives_locked_store(tmp_path, monkeypatch):
    manager = _locked_store(tmp_path, monkeypatch)
    with patch("keyring.get_password", return_value=None):
        manager.list_keys()
