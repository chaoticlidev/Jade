"""Tests for the database layer."""
from __future__ import annotations


def test_schema_version_created(conn):
    from jade.database.models import SCHEMA_VERSION

    cur = conn.execute("SELECT version FROM schema_version")
    assert cur.fetchone()[0] == SCHEMA_VERSION
    assert SCHEMA_VERSION == 3


def test_position_crud(conn):
    from jade.portfolio import PortfolioStore

    store = PortfolioStore(conn)
    store.add_position("AAPL", 10, 150.0)
    assert len(store.list_positions()) == 1
    store.add_position("AAPL", 20, 155.0)  # upsert
    assert len(store.list_positions()) == 1
    assert store.list_positions()[0].quantity == 20
    store.remove_position("AAPL")
    assert store.list_positions() == []


def test_retention_archives_triggered_alerts(conn):
    from datetime import datetime, timedelta

    from jade.database.retention import apply_retention

    conn.execute(
        "INSERT INTO alerts (symbol, condition, threshold, triggered, triggered_at) "
        "VALUES ('AAPL', 'above', 100, 1, ?)",
        ((datetime.now() - timedelta(days=40)).strftime("%Y-%m-%d %H:%M:%S"),),
    )
    summary = apply_retention(conn)
    assert summary["alerts_archived"] == 1
