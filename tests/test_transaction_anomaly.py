"""Tests for the transaction Isolation Forest detector."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from jade.ml.transaction_anomaly import TransactionAnomalyDetector, category_slug

NOW = datetime(2026, 6, 1, tzinfo=timezone.utc)


def _seed(conn, count: int = 40):
    categories = ["Groceries", "Dining", "Transport"]
    for index in range(count):
        amount = 20.0 + (index % 50)
        conn.execute(
            "INSERT INTO transactions (date, amount, type, category) "
            "VALUES (?, ?, 'expense', ?)",
            (f"2026-01-{index % 28 + 1:02d}", -amount, categories[index % 3]),
        )
    conn.commit()


def _detector(tmp_path):
    return TransactionAnomalyDetector(
        model_path=tmp_path / "anomaly.pkl", now=lambda: NOW
    , allow_external=True)


def test_category_slug_is_safe():
    assert category_slug("Whole Foods") == "whole_foods"
    assert category_slug("====") == "uncategorized"


def test_needs_ten_transactions(conn, tmp_path):
    detector = _detector(tmp_path)
    result = detector.train(conn)
    assert "error" in result
    assert detector.is_trained is False


def test_large_grocery_charge_is_anomaly_small_is_not(conn, tmp_path):
    pytest.importorskip("sklearn")
    _seed(conn)
    detector = _detector(tmp_path)
    result = detector.train(conn)
    assert result["trained"] is True
    assert result["samples"] == 40

    small = detector.detect_anomaly(50.0, "Groceries", "2026-02-10")
    large = detector.detect_anomaly(500.0, "Groceries", "2026-02-10")
    assert small["anomaly"] is False
    assert large["anomaly"] is True
    assert small["trained"] is True
    assert large["trained"] is True


def test_untrained_detector_returns_safe_default(tmp_path):
    result = _detector(tmp_path).detect_anomaly(500.0, "Groceries")
    assert result == {"anomaly": False, "score": 0.0, "trained": False}


def test_feature_names_are_used_for_alignment(conn, tmp_path, monkeypatch):
    pytest.importorskip("sklearn")
    _seed(conn)
    detector = _detector(tmp_path)
    detector.train(conn)
    expected = [str(name) for name in detector.model.feature_names_in_]
    seen = {}

    original = detector._matrix

    def capture(features, names):
        seen["names"] = list(names)
        return original(features, names)

    monkeypatch.setattr(detector, "_matrix", capture)
    detector.detect_anomaly(50.0, "Groceries", "2026-02-10")
    assert seen["names"] == expected


def test_new_category_does_not_crash_inference(conn, tmp_path):
    pytest.importorskip("sklearn")
    _seed(conn)
    detector = _detector(tmp_path)
    detector.train(conn)
    result = detector.detect_anomaly(50.0, "Brand New Category", "2026-02-10")
    assert isinstance(result["anomaly"], bool)


def test_lookback_excludes_old_transactions(conn, tmp_path):
    pytest.importorskip("sklearn")
    conn.execute(
        "INSERT INTO transactions (date, amount, type, category) "
        "VALUES ('2020-01-01', -50.0, 'expense', 'Groceries')"
    )
    _seed(conn)
    detector = _detector(tmp_path)
    result = detector.train(conn, lookback_days=365)
    assert result["samples"] == 40


def test_save_load_roundtrip(conn, tmp_path):
    pytest.importorskip("sklearn")
    _seed(conn)
    first = _detector(tmp_path)
    first.train(conn)

    second = _detector(tmp_path)
    assert second.is_trained is True
    assert second.status()["categories"] == first.status()["categories"]
    assert second.detect_anomaly(500.0, "Groceries")["anomaly"] is True


def test_corrupt_model_is_ignored(tmp_path):
    path = tmp_path / "anomaly.pkl"
    path.write_bytes(b"garbage")
    detector = TransactionAnomalyDetector(model_path=path, allow_external=True)
    assert detector.is_trained is False
