"""Tests for database-backed volume anomaly training."""
from __future__ import annotations

import pytest

from jade.ml import VolumeAnomalyDetector, train_volume_anomaly


def _seed(conn, count=40):
    for index in range(count):
        if index < 28:
            timestamp = f"2026-01-{index + 1:02d} 00:00:00"
        else:
            timestamp = f"2026-02-{index - 27:02d} 00:00:00"
        conn.execute(
            "INSERT INTO price_history (symbol, timestamp, close, volume) "
            "VALUES ('AAPL', ?, 100.0, ?)",
            (timestamp, 1000 + (index % 20)),
        )
    conn.commit()


def test_train_volume_anomaly_requires_ten_rows(conn, tmp_path, monkeypatch):
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    result = train_volume_anomaly(conn, "AAPL")
    assert "error" in result
    assert result["samples"] == 0


def test_train_volume_anomaly_from_database(conn, tmp_path, monkeypatch):
    pytest.importorskip("sklearn")
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    _seed(conn)
    result = train_volume_anomaly(conn, "aapl")
    assert result["trained"] is True
    assert result["samples"] == 40
    assert result["symbol"] == "AAPL"
    assert result["prediction"] == "not supported"
    assert "price" not in result
    assert (tmp_path / ".jade" / "models" / "volume_anomaly_AAPL.pkl").exists()
    assert VolumeAnomalyDetector("AAPL").is_trained is True


def test_train_volume_anomaly_respects_lookback(conn, tmp_path, monkeypatch):
    pytest.importorskip("sklearn")
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    conn.execute(
        "INSERT INTO price_history (symbol, timestamp, close, volume) "
        "VALUES ('AAPL', '2020-01-01 00:00:00', 100.0, 1000.0)"
    )
    _seed(conn)
    result = train_volume_anomaly(conn, "AAPL", lookback_days=365)
    assert result["samples"] == 40
