"""Tests for structured logging persisted to SQLite."""
from __future__ import annotations

import pytest
import structlog


@pytest.fixture
def sink(tmp_path):
    from jade.logging_setup import configure_logging

    configured = configure_logging(tmp_path / "logs.sqlite")
    yield configured
    configured.close()
    structlog.reset_defaults()


def test_structured_event_is_written_to_sqlite(sink, tmp_path):
    from jade.logging_setup import get_logger, read_logs

    get_logger("jade.test").info("migration.complete", migrated_rows=3)
    rows = read_logs(tmp_path / "logs.sqlite")
    assert len(rows) == 1
    assert rows[0]["event"] == "migration.complete"
    assert rows[0]["level"] == "INFO"
    assert rows[0]["context"]["migrated_rows"] == 3


def test_secret_values_are_not_logged_by_key_lookup(sink, tmp_path, monkeypatch):

    from jade.logging_setup import read_logs
    from jade.security.keys import KeyManager

    monkeypatch.setenv("OPENAI_API_KEY", "super-secret-value")
    KeyManager(config_dir=tmp_path).get("OPENAI_API_KEY")
    rows = read_logs(tmp_path / "logs.sqlite")
    assert all("super-secret-value" not in str(row) for row in rows)


def test_read_logs_handles_missing_database(tmp_path):
    from jade.logging_setup import read_logs

    assert read_logs(tmp_path / "nope.sqlite") == []
