"""Database connection helpers and schema initialization for Jade.

When a passphrase is configured, SQLCipher is required. A missing SQLCipher
driver raises an error instead of silently falling back to an unencrypted
database, which would expose financial data without the user's knowledge.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path


class DatabaseEncryptionError(RuntimeError):
    """Raised when an encrypted database is requested but unavailable."""


def get_connection(db_path: str, passphrase: str = ""):
    """Open a SQLite connection, using SQLCipher when a passphrase is set."""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    if passphrase:
        try:
            from pysqlcipher3 import dbapi2 as sqlcipher
        except ImportError as exc:  # pragma: no cover - depends on local install
            raise DatabaseEncryptionError(
                "A database passphrase is configured but pysqlcipher3 is not "
                "installed. Install SQLCipher support or remove the passphrase."
            ) from exc
        conn = sqlcipher.connect(db_path)
        # Parameterized key avoids SQL injection through the passphrase.
        conn.execute("PRAGMA key = ?", (passphrase,))
        conn.execute("PRAGMA cipher_compatibility = 3")
        conn.row_factory = sqlite3.Row
        return conn

    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_schema(conn) -> None:
    """Create the current schema and migrate any beta database in place."""
    from .migration import migrate

    migrate(conn)
