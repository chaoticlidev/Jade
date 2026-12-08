"""Tests for the `jade ml` CLI surface."""
from __future__ import annotations

import pytest

from jade.config import JadeConfig
from jade.main import main


def _config_for(tmp_path, monkeypatch):
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    cfg = JadeConfig.load()
    cfg.db_path = str(tmp_path / "jade.db")
    monkeypatch.setattr("jade.main.JadeConfig.load", lambda: cfg)
    return cfg


def test_status_on_fresh_install(tmp_path, monkeypatch, capsys):
    _config_for(tmp_path, monkeypatch)
    assert main(["ml", "status"]) == 0
    output = capsys.readouterr().out
    assert "Categorizer trained: False" in output
    assert "Seed rules:" in output
    assert "Transaction anomaly trained: False" in output
    assert "Volume anomaly models: none" in output


def test_retrain_requires_enough_labels(tmp_path, monkeypatch, capsys):
    _config_for(tmp_path, monkeypatch)
    assert main(["ml", "retrain", "categorizer"]) == 1
    assert "Not enough labeled expenses" in capsys.readouterr().err


def test_retrain_trains_from_database(tmp_path, monkeypatch, capsys):
    pytest.importorskip("sklearn")
    cfg = _config_for(tmp_path, monkeypatch)
    from jade.database.connection import get_connection, init_schema

    conn = get_connection(cfg.resolved_db_path(), cfg.db_passphrase)
    init_schema(conn)
    for index in range(20):
        conn.execute(
            "INSERT INTO transactions (date, amount, type, category, description) "
            "VALUES ('2026-01-15', -10.0, 'expense', ?, ?)",
            ("Groceries" if index % 2 else "Transport", f"merchant {index} market"),
        )
    conn.commit()
    conn.close()

    assert main(["ml", "retrain", "categorizer"]) == 0
    assert "Trained categorizer on 20" in capsys.readouterr().out


def test_retrain_categorizer_force_below_twenty(tmp_path, monkeypatch, capsys):
    pytest.importorskip("sklearn")
    cfg = _config_for(tmp_path, monkeypatch)
    from jade.database.connection import get_connection, init_schema

    conn = get_connection(cfg.resolved_db_path(), cfg.db_passphrase)
    init_schema(conn)
    for index in range(4):
        conn.execute(
            "INSERT INTO transactions (date, amount, type, category, description) "
            "VALUES ('2026-01-15', -10.0, 'expense', ?, ?)",
            ("Groceries" if index % 2 else "Transport", f"merchant {index} market"),
        )
    conn.commit()
    conn.close()

    assert main(["ml", "retrain", "categorizer"]) == 0
    assert "Trained categorizer on 4" in capsys.readouterr().out


def test_retrain_transaction_anomaly(tmp_path, monkeypatch, capsys):
    pytest.importorskip("sklearn")
    cfg = _config_for(tmp_path, monkeypatch)
    from datetime import datetime, timedelta

    from jade.database.connection import get_connection, init_schema

    conn = get_connection(cfg.resolved_db_path(), cfg.db_passphrase)
    init_schema(conn)
    categories = ["Groceries", "Dining", "Transport"]
    for index in range(20):
        day = (datetime.now() - timedelta(days=index)).strftime("%Y-%m-%d")
        conn.execute(
            "INSERT INTO transactions (date, amount, type, category) "
            "VALUES (?, ?, 'expense', ?)",
            (day, -(20.0 + index), categories[index % 3]),
        )
    conn.commit()
    conn.close()

    assert main(["ml", "retrain", "transaction-anomaly"]) == 0
    assert "Trained transaction anomaly model on 20" in capsys.readouterr().out

    assert main(["ml", "status"]) == 0
    assert "Transaction anomaly trained: True" in capsys.readouterr().out
