"""Beta-to-public schema migration.

The beta schema stored spending in ``expenses`` with positive amounts. Public
v1.0 stores all money movement in ``transactions`` with signed amounts, so an
expense is copied as ``-abs(amount)`` with ``type='expense'``.

The migration is deliberately non-destructive: the legacy ``expenses`` table
is left in place so a failed or interrupted upgrade never loses data. It is
also idempotent, because rows are copied only when their original id is not
already present in ``transactions``.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from .models import BETA_SCHEMA_VERSION, SCHEMA_STATEMENTS, SCHEMA_VERSION

_MIGRATION_SAVEPOINT = "jade_schema_migration"


@dataclass(frozen=True)
class MigrationResult:
    """Outcome of a schema migration, useful for CLI output and tests."""

    from_version: int
    to_version: int
    migrated_rows: int

    @property
    def was_needed(self) -> bool:
        return self.from_version < self.to_version


def _schema_version_table_exists(conn: sqlite3.Connection) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_version'"
    ).fetchone()
    return row is not None


def _table_exists(conn: sqlite3.Connection, name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
    ).fetchone()
    return row is not None


def read_schema_version(conn: sqlite3.Connection) -> int:
    """Return the recorded schema version, inferring beta when unmarked.

    A database with an ``expenses`` table but no version marker is a beta
    database. A completely empty database is treated as a fresh public v1.0
    database so that no migration is attempted.
    """
    if _schema_version_table_exists(conn):
        row = conn.execute("SELECT version FROM schema_version").fetchone()
        if row is not None:
            return int(row[0])
    if _table_exists(conn, "expenses"):
        return BETA_SCHEMA_VERSION
    return SCHEMA_VERSION


def _write_schema_version(conn: sqlite3.Connection, version: int) -> None:
    conn.execute("DELETE FROM schema_version")
    conn.execute("INSERT INTO schema_version (version) VALUES (?)", (version,))


def _column_exists(conn: sqlite3.Connection, table: str, column: str) -> bool:
    rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
    return any(row[1] == column for row in rows)


def _create_current_schema(conn: sqlite3.Connection) -> None:
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_version (version INTEGER PRIMARY KEY)"
    )
    if conn.execute("SELECT version FROM schema_version").fetchone() is None:
        conn.execute("INSERT INTO schema_version (version) VALUES (?)", (SCHEMA_VERSION,))
    for statement in SCHEMA_STATEMENTS:
        conn.execute(statement)
    # CREATE TABLE IF NOT EXISTS does not add columns to an existing table.
    if _table_exists(conn, "wishlists") and not _column_exists(conn, "wishlists", "category"):
        conn.execute(
            "ALTER TABLE wishlists ADD COLUMN category TEXT DEFAULT 'Uncategorized'"
        )


def _upgrade_to_v3(conn: sqlite3.Connection) -> None:
    """Add the columns and tables introduced for full web management."""
    _create_current_schema(conn)
    for name in ("Subscription", "Bill", "Membership"):
        conn.execute("INSERT OR IGNORE INTO subscription_types (name) VALUES (?)", (name,))


def _copy_beta_expenses(conn: sqlite3.Connection) -> int:
    """Copy legacy expense rows into signed transactions, preserving ids."""
    if not _table_exists(conn, "expenses"):
        return 0
    before = conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
    conn.execute(
        """
        INSERT INTO transactions (id, date, amount, type, category, description, account)
        SELECT e.id, e.date, -ABS(e.amount), 'expense', e.category, e.description, e.account
        FROM expenses AS e
        WHERE NOT EXISTS (SELECT 1 FROM transactions AS t WHERE t.id = e.id)
        ORDER BY e.id
        """
    )
    after = conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
    # Keep AUTOINCREMENT aligned with the imported ids.
    conn.execute(
        "UPDATE sqlite_sequence SET seq = (SELECT MAX(id) FROM transactions) "
        "WHERE name = 'transactions'"
    )
    return after - before


def migrate(conn: sqlite3.Connection) -> MigrationResult:
    """Upgrade a beta database in place to the public v1.0 schema.

    Uses a SAVEPOINT so it composes with callers that already have an open
    transaction. On any error the schema is rolled back to its prior state.
    """
    current = read_schema_version(conn)
    if current >= SCHEMA_VERSION:
        # A fresh or already-upgraded database still needs its tables created,
        # and seeded subscription types are safe to insert idempotently.
        _upgrade_to_v3(conn)
        conn.commit()
        return MigrationResult(current, current, 0)

    conn.execute(f"SAVEPOINT {_MIGRATION_SAVEPOINT}")
    try:
        _create_current_schema(conn)
        migrated = _copy_beta_expenses(conn)
        if current < 3:
            _upgrade_to_v3(conn)
        _write_schema_version(conn, SCHEMA_VERSION)
        conn.execute(f"RELEASE SAVEPOINT {_MIGRATION_SAVEPOINT}")
    except Exception:
        conn.execute(f"ROLLBACK TO SAVEPOINT {_MIGRATION_SAVEPOINT}")
        conn.execute(f"RELEASE SAVEPOINT {_MIGRATION_SAVEPOINT}")
        raise
    conn.commit()
    return MigrationResult(current, SCHEMA_VERSION, migrated)
