"""Tests for ConfigEncryptor."""
from __future__ import annotations

import os

import pytest


@pytest.fixture
def passphrase():
    # Random per test: no hardcoded secrets.
    return os.urandom(32).hex()


def test_encrypt_decrypt_roundtrip(passphrase):
    from jade.security.encryption import ConfigEncryptor

    encryptor = ConfigEncryptor(passphrase)
    payload = encryptor.encrypt_text("super-secret-config-value")
    assert encryptor.decrypt_text(payload) == "super-secret-config-value"
    assert b"super-secret-config-value" not in payload


def test_salt_is_random_and_stored_with_ciphertext(passphrase):
    from jade.security.encryption import SALT_BYTES, ConfigEncryptor, EncryptedPayload

    encryptor = ConfigEncryptor(passphrase)
    first = encryptor.encrypt_text("same")
    second = encryptor.encrypt_text("same")
    assert first != second
    assert len(EncryptedPayload.from_bytes(first).salt) == SALT_BYTES
    assert first[:SALT_BYTES] != second[:SALT_BYTES]


def test_wrong_passphrase_cannot_decrypt(passphrase):
    from jade.security.encryption import ConfigEncryptor, DecryptionError

    payload = ConfigEncryptor(passphrase).encrypt_text("secret")
    with pytest.raises(DecryptionError):
        ConfigEncryptor(os.urandom(32).hex()).decrypt(payload)


def test_truncated_payload_rejected(passphrase):
    from jade.security.encryption import ConfigEncryptor, DecryptionError

    with pytest.raises(DecryptionError):
        ConfigEncryptor(passphrase).decrypt(b"short")


def test_derivation_parameters(passphrase):
    from jade.security.encryption import (
        KEY_BYTES,
        PBKDF2_ITERATIONS,
        SALT_BYTES,
        ConfigEncryptor,
    )

    assert PBKDF2_ITERATIONS == 600_000
    key = ConfigEncryptor(passphrase).derive_key(b"0" * SALT_BYTES)
    assert len(key) == 44  # urlsafe base64 of a 32-byte key
    assert KEY_BYTES == 32


def test_empty_passphrase_rejected():
    from jade.security.encryption import ConfigEncryptor

    with pytest.raises(ValueError):
        ConfigEncryptor("")
