"""Tests for atomic CSV import and round-trip-safe export."""
from __future__ import annotations

import sqlite3

import pytest

from jade.data.importers import (
    CsvImportError,
    export_expenses_csv,
    import_expenses_csv,
)


def _seed(conn):
    conn.execute(
        "INSERT INTO transactions (date, amount, type, category, description, account) "
        "VALUES (?, ?, 'expense', ?, ?, ?)",
        ("2026-01-01", -50.0, "Food", "Lunch, with \"quotes\"", "Checking"),
    )
    conn.execute(
        "INSERT INTO transactions (date, amount, type, category, description, account) "
        "VALUES (?, ?, 'expense', ?, ?, ?)",
        ("2026-01-02", -12.5, "Transport", "Bus", "Cash"),
    )
    conn.commit()


def _rows(conn):
    return [
        tuple(row)
        for row in conn.execute(
            "SELECT date, ABS(amount), COALESCE(description, ''), category, "
            "COALESCE(account, '') FROM transactions WHERE type='expense' ORDER BY id"
        ).fetchall()
    ]


def test_export_import_round_trip_preserves_data(conn, tmp_path):
    from jade.database.connection import init_schema

    _seed(conn)
    original = _rows(conn)
    path = tmp_path / "expenses.csv"
    export_expenses_csv(conn, str(path))

    fresh = sqlite3.connect(":memory:")
    fresh.row_factory = sqlite3.Row
    init_schema(fresh)
    count = import_expenses_csv(fresh, str(path))
    assert count == 2
    assert _rows(fresh) == original
    fresh.close()


def test_missing_required_columns_writes_nothing(conn, tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("description,category\nLunch,Food\n", encoding="utf-8")
    with pytest.raises(CsvImportError, match="Missing required column"):
        import_expenses_csv(conn, str(path))
    assert conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0] == 0


def test_auto_detects_alternate_headers_and_skips_duplicates(conn, tmp_path):
    path = tmp_path / "alt.csv"
    path.write_text(
        "Transaction Date,Value,Memo,Category\n"
        "2026-03-01,25.00,Coffee,Food\n"
        "2026-03-01,25.00,Coffee,Food\n",
        encoding="utf-8",
    )
    assert import_expenses_csv(conn, str(path)) == 1
    assert import_expenses_csv(conn, str(path)) == 0
    assert conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0] == 1


def test_invalid_amount_writes_nothing(conn, tmp_path):
    path = tmp_path / "bad_amount.csv"
    path.write_text("Date,Amount\n2026-01-01,abc\n", encoding="utf-8")
    with pytest.raises(CsvImportError, match="Invalid amount"):
        import_expenses_csv(conn, str(path))
    assert conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0] == 0
