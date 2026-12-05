"""Symmetric encryption for Jade configuration and secret files.

A fresh random salt is generated for every encryption and stored alongside the
Fernet token. The Fernet key itself is derived from the passphrase with
PBKDF2-HMAC-SHA256 so no application key is ever hardcoded or written to disk.
"""
from __future__ import annotations

import base64
import os
from dataclasses import dataclass

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

SALT_BYTES = 16
KEY_BYTES = 32
PBKDF2_ITERATIONS = 600_000


class DecryptionError(ValueError):
    """Raised when a stored payload cannot be decrypted with this passphrase."""


@dataclass(frozen=True)
class EncryptedPayload:
    """The salt and ciphertext that make up one encrypted blob."""

    salt: bytes
    ciphertext: bytes

    def to_bytes(self) -> bytes:
        return self.salt + self.ciphertext

    @classmethod
    def from_bytes(cls, payload: bytes) -> "EncryptedPayload":
        if len(payload) <= SALT_BYTES:
            raise DecryptionError("Encrypted payload is truncated or empty.")
        return cls(salt=payload[:SALT_BYTES], ciphertext=payload[SALT_BYTES:])


class ConfigEncryptor:
    """Encrypt and decrypt bytes using a passphrase-derived Fernet key."""

    def __init__(self, passphrase: str | bytes):
        if isinstance(passphrase, str):
            passphrase = passphrase.encode("utf-8")
        if not passphrase:
            raise ValueError("A non-empty passphrase is required for encryption.")
        self._passphrase = passphrase

    def derive_key(self, salt: bytes) -> bytes:
        """Derive a URL-safe Fernet key from the passphrase and salt."""
        if len(salt) != SALT_BYTES:
            raise ValueError(f"Salt must be exactly {SALT_BYTES} bytes.")
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=KEY_BYTES,
            salt=salt,
            iterations=PBKDF2_ITERATIONS,
        )
        return base64.urlsafe_b64encode(kdf.derive(self._passphrase))

    def encrypt(self, plaintext: bytes) -> bytes:
        """Return ``salt + Fernet token`` for the given plaintext bytes."""
        salt = os.urandom(SALT_BYTES)
        token = Fernet(self.derive_key(salt)).encrypt(plaintext)
        return salt + token

    def encrypt_text(self, plaintext: str) -> bytes:
        return self.encrypt(plaintext.encode("utf-8"))

    def decrypt(self, payload: bytes) -> bytes:
        """Recover plaintext from a ``salt + token`` blob."""
        parts = EncryptedPayload.from_bytes(payload)
        try:
            return Fernet(self.derive_key(parts.salt)).decrypt(parts.ciphertext)
        except InvalidToken as exc:
            raise DecryptionError(
                "Unable to decrypt payload. Check the passphrase and file integrity."
            ) from exc

    def decrypt_text(self, payload: bytes) -> str:
        return self.decrypt(payload).decode("utf-8")
