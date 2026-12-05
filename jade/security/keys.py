"""Secret lookup with environment, keyring, and encrypted-file backends.

Resolution order is intentional: environment variables first (so operators can
override locally), then the system keyring, then ``~/.jade/keys.enc``. The
encrypted file is only usable with a master passphrase from
``JADE_KEYSTORE_PASSPHRASE`` or the keyring entry ``keystore_passphrase``.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any

from ..logging_setup import get_logger
from .encryption import ConfigEncryptor, DecryptionError

KEYRING_SERVICE = "jade"
KEYSTORE_PASSPHRASE_ENTRY = "keystore_passphrase"
KEYSTORE_FILENAME = "keys.enc"

# Keys Jade knows about. Other uppercase names are still accepted so future
# providers can be added without a code change here.
SUPPORTED_KEYS: tuple[str, ...] = (
    "OPENAI_API_KEY",
    "OPENROUTER_API_KEY",
    "ANTHROPIC_API_KEY",
    "DEEPSEEK_API_KEY",
    "NVIDIA_API_KEY",
    "GLM_API_KEY",
    "KIMI_API_KEY",
    "QWEN_API_KEY",
    "MISTRAL_API_KEY",
    "GOOGLE_API_KEY",
    "GROQ_API_KEY",
    "ANT_LING_API_KEY",
    "CUSTOM_OPENAI_API_KEY",
    "ALPHA_VANTAGE_API_KEY",
    "TELEGRAM_BOT_TOKEN",
    "DISCORD_WEBHOOK_URL",
    "JADE_DB_PASSPHRASE",
    "JADE_KEYSTORE_PASSPHRASE",
)

_NAME_PATTERN = re.compile(r"^[A-Z][A-Z0-9_]*$")

log = get_logger("jade.security.keys")


class KeyStoreError(RuntimeError):
    """Raised when the encrypted key store cannot be read or written."""


def _normalize_name(name: str) -> str:
    candidate = name.strip().upper()
    if not _NAME_PATTERN.match(candidate):
        raise ValueError(f"Invalid key name: {name!r}")
    return candidate


class KeyManager:
    """Resolve and store secrets across environment, keyring, and file."""

    def __init__(
        self,
        config_dir: str | Path | None = None,
        encryptor: ConfigEncryptor | None = None,
    ):
        self.config_dir = Path(
            os.path.expanduser(os.path.expandvars(str(config_dir or "~/.jade")))
        )
        self.keystore_path = self.config_dir / KEYSTORE_FILENAME
        self._cipher = encryptor

    # -- public API ---------------------------------------------------------

    def get(self, name: str) -> str | None:
        """Return the secret for *name*, or None when it is not configured."""
        key = _normalize_name(name)

        env_value = os.getenv(key)
        if env_value:
            log.debug("secret.resolved", key=key, source="environment")
            return env_value

        keyring_value = self._get_from_keyring(key)
        if keyring_value:
            log.debug("secret.resolved", key=key, source="keyring")
            return keyring_value

        file_value = self._get_from_file(key)
        if file_value:
            log.debug("secret.resolved", key=key, source="encrypted_file")
            return file_value

        log.debug("secret.missing", key=key)
        return None

    def set(self, name: str, value: str) -> str:
        """Store a secret and return the backend used (``keyring`` or ``file``)."""
        key = _normalize_name(name)
        if not value:
            raise ValueError("Secret value must not be empty.")

        try:
            import keyring

            keyring.set_password(KEYRING_SERVICE, key, value)
            log.info("secret.stored", key=key, source="keyring")
            return "keyring"
        except Exception as exc:  # keyring errors vary widely by backend
            log.info("secret.keyring_unavailable", key=key, error=type(exc).__name__)

        store = self._read_store()
        store[key] = value
        self._write_store(store)
        log.info("secret.stored", key=key, source="encrypted_file")
        return "file"

    def delete(self, name: str) -> None:
        """Remove a secret from every backend where it is present."""
        key = _normalize_name(name)
        try:
            import keyring

            keyring.delete_password(KEYRING_SERVICE, key)
        except Exception:  # missing secret or unavailable backend
            pass
        store = self._read_store()
        if key in store:
            del store[key]
            self._write_store(store)

    def list_keys(self) -> list[str]:
        """List configured key names without exposing any values."""
        found: set[str] = set()
        for key in SUPPORTED_KEYS:
            if os.getenv(key):
                found.add(key)
        found.update(self._list_keyring_keys())
        found.update(self._read_store_if_unlocked())
        return sorted(found)

    # -- backends -----------------------------------------------------------

    @staticmethod
    def _get_from_keyring(key: str) -> str | None:
        try:
            import keyring

            return keyring.get_password(KEYRING_SERVICE, key)
        except Exception as exc:  # no recommended backend, locked vault, etc.
            log.debug("secret.keyring_unavailable", key=key, error=type(exc).__name__)
            return None

    def _list_keyring_keys(self) -> set[str]:
        keys: set[str] = set()
        for key in SUPPORTED_KEYS:
            if self._get_from_keyring(key):
                keys.add(key)
        return keys

    def _get_from_file(self, key: str) -> str | None:
        if not self.keystore_path.exists():
            return None
        return self._read_store_if_unlocked().get(key)

    def _read_store_if_unlocked(self) -> dict[str, Any]:
        """Read the encrypted store, treating a missing passphrase as empty.

        A locked store is a user-facing state, not a startup failure. Callers
        that need to write still use ``_read_store`` and receive the error.
        """
        try:
            return self._read_store()
        except KeyStoreError as exc:
            log.warning("secret.store_locked", reason=str(exc))
            return {}

    def _master_passphrase(self) -> str:
        env_value = os.getenv("JADE_KEYSTORE_PASSPHRASE")
        if env_value:
            return env_value
        try:
            import keyring

            stored = keyring.get_password(KEYRING_SERVICE, KEYSTORE_PASSPHRASE_ENTRY)
            if stored:
                return stored
        except Exception:
            pass
        raise KeyStoreError(
            "The encrypted key store needs a master passphrase. Set "
            "JADE_KEYSTORE_PASSPHRASE or store 'keystore_passphrase' in the keyring."
        )

    def _get_encryptor(self) -> ConfigEncryptor:
        if self._cipher is None:
            self._cipher = ConfigEncryptor(self._master_passphrase())
        return self._cipher

    def _read_store(self) -> dict[str, Any]:
        if not self.keystore_path.exists():
            return {}
        try:
            plaintext = self._get_encryptor().decrypt(self.keystore_path.read_bytes())
            data = json.loads(plaintext)
        except DecryptionError as exc:
            raise KeyStoreError(str(exc)) from exc
        except (ValueError, UnicodeDecodeError) as exc:
            raise KeyStoreError("The encrypted key store contains invalid data.") from exc
        if not isinstance(data, dict):
            raise KeyStoreError("The encrypted key store must contain a JSON object.")
        return data

    def _write_store(self, store: dict[str, Any]) -> None:
        self.config_dir.mkdir(parents=True, exist_ok=True)
        payload = self._get_encryptor().encrypt_text(json.dumps(store, sort_keys=True))
        fd, tmp_name = tempfile.mkstemp(dir=self.config_dir, prefix="keys.", suffix=".tmp")
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(payload)
            try:
                os.chmod(tmp_name, 0o600)
            except OSError:
                pass  # Windows ignores POSIX mode bits; the file is encrypted.
            os.replace(tmp_name, self.keystore_path)
        except BaseException:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
            raise
