"""Database connection helpers for Jade.

Supports SQLCipher (via ``pysqlcipher3``) when a passphrase is configured,
falling back to the standard ``sqlite3`` module otherwise.
"""
from __future__ import annotations

import os
from pathlib import Path


def get_connection(db_path: str, passphrase: str = ""):
    """Open a SQLite connection.

    Uses pysqlcipher3 when *passphrase* is provided and the driver is
    installed; otherwise falls back to the standard library ``sqlite3``.
    """
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    if passphrase:
        try:
            from pysqlcipher3 import dbapi2 as sqlcipher

            conn = sqlcipher.connect(db_path)
            conn.execute("PRAGMA key = ?", (passphrase,))
            conn.execute("PRAGMA cipher_compatibility = 3")
            return conn
        except ImportError:
            # Fall back to plaintext sqlite3 if SQLCipher isn't available.
            pass

    import sqlite3

    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_schema(conn) -> None:
    """Create all tables and the schema version marker if missing."""
    from .models import SCHEMA_VERSION, SCHEMA_STATEMENTS

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_version (
            version INTEGER PRIMARY KEY
        )
        """
    )
    cur = conn.execute("SELECT version FROM schema_version")
    row = cur.fetchone()
    if row is None:
        conn.execute("INSERT INTO schema_version (version) VALUES (?)", (SCHEMA_VERSION,))

    for statement in SCHEMA_STATEMENTS:
        conn.execute(statement)
    conn.commit()
