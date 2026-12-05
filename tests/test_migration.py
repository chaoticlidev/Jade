"""Tests for beta-to-public schema migration."""
from __future__ import annotations

import sqlite3


def _beta_database(path):
    """Create a realistic v1.2 beta database on disk."""
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE schema_version (version INTEGER PRIMARY KEY)")
    conn.execute("INSERT INTO schema_version (version) VALUES (1)")
    conn.execute(
        """
        CREATE TABLE expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            amount REAL NOT NULL,
            category TEXT DEFAULT 'Uncategorized',
            description TEXT,
            account TEXT
        )
        """
    )
    rows = [
        (1, "2026-01-01", 12.50, "Food", "Lunch", "Checking"),
        (2, "2026-01-02", 99.99, "Shopping", "Boots", "Credit"),
        (3, "2026-01-03", 5.00, "Transport", "Bus", None),
    ]
    conn.executemany(
        "INSERT INTO expenses (id, date, amount, category, description, account) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        rows,
    )
    conn.commit()
    conn.close()


def test_fresh_database_gets_current_schema(conn):
    from jade.database.models import SCHEMA_VERSION

    assert conn.execute("SELECT version FROM schema_version").fetchone()[0] == SCHEMA_VERSION
    names = {
        row[0]
        for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
    }
    assert "transactions" in names
    assert "expenses" not in names


def test_beta_migration_preserves_all_rows(tmp_path):
    from jade.database.connection import init_schema
    from jade.database.models import SCHEMA_VERSION

    db_path = tmp_path / "beta.db"
    _beta_database(db_path)

    conn = sqlite3.connect(db_path)
    init_schema(conn)

    rows = conn.execute(
        "SELECT id, date, amount, type, category, description, account "
        "FROM transactions ORDER BY id"
    ).fetchall()
    assert len(rows) == 3
    assert rows[0][1:] == ("2026-01-01", -12.50, "expense", "Food", "Lunch", "Checking")
    assert rows[1][2] == -99.99
    assert rows[2][6] is None
    assert [row[0] for row in rows] == [1, 2, 3]
    assert conn.execute("SELECT version FROM schema_version").fetchone()[0] == SCHEMA_VERSION
    # Non-destructive: the legacy table remains for rollback.
    assert conn.execute("SELECT COUNT(*) FROM expenses").fetchone()[0] == 3
    conn.close()


def test_migration_is_idempotent(tmp_path):
    from jade.database.migration import migrate

    db_path = tmp_path / "beta.db"
    _beta_database(db_path)
    conn = sqlite3.connect(db_path)

    first = migrate(conn)
    second = migrate(conn)

    assert first.migrated_rows == 3
    assert second.migrated_rows == 0
    assert second.was_needed is False
    assert conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0] == 3
    conn.close()


def test_unmarked_beta_database_is_inferred(tmp_path):
    from jade.database.migration import migrate, read_schema_version

    db_path = tmp_path / "unmarked.db"
    conn = sqlite3.connect(db_path)
    conn.execute(
        "CREATE TABLE expenses (id INTEGER PRIMARY KEY, date TEXT, amount REAL, "
        "category TEXT, description TEXT, account TEXT)"
    )
    conn.execute("INSERT INTO expenses VALUES (1, '2026-02-01', 20.0, 'Food', '', '')")
    conn.commit()

    assert read_schema_version(conn) == 1
    result = migrate(conn)
    assert result.migrated_rows == 1
    assert conn.execute("SELECT amount FROM transactions").fetchone()[0] == -20.0
    conn.close()


def test_next_transaction_continues_after_imported_ids(tmp_path):
    from jade.database.connection import init_schema

    db_path = tmp_path / "beta.db"
    _beta_database(db_path)
    conn = sqlite3.connect(db_path)
    init_schema(conn)
    conn.execute(
        "INSERT INTO transactions (date, amount, type) VALUES ('2026-02-01', -1.0, 'expense')"
    )
    conn.commit()
    assert conn.execute("SELECT MAX(id) FROM transactions").fetchone()[0] == 4
    conn.close()
