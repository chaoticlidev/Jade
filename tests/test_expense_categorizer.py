"""Tests for cold-start and learned expense categorization."""
from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from jade.ml.categorizer import CategorizationResult, ExpenseCategorizer


def _label(conn, description: str, category: str, count: int = 1):
    for _ in range(count):
        conn.execute(
            "INSERT INTO transactions (date, amount, type, category, description) "
            "VALUES ('2026-01-15', -10.0, 'expense', ?, ?)",
            (category, description),
        )
    conn.commit()


def test_fresh_install_uses_seed_rules(conn, tmp_path):
    categorizer = ExpenseCategorizer(
        conn=conn, model_path=tmp_path / "cat.pkl", allow_external=True
    )
    result = categorizer.categorize("WHOLE FOODS MARKET")
    assert isinstance(result, CategorizationResult)
    assert result.category == "Groceries"
    assert result.source == "seed"
    assert result.confidence == 1.0


def test_unknown_description_uses_default(conn, tmp_path):
    categorizer = ExpenseCategorizer(
        conn=conn, model_path=tmp_path / "cat.pkl", allow_external=True
    )
    result = categorizer.categorize("random unmatched text")
    assert result.category == "Uncategorized"
    assert result.source == "default"


def test_needs_twenty_labels_to_train(conn, tmp_path):
    categorizer = ExpenseCategorizer(
        conn=conn, model_path=tmp_path / "cat.pkl", allow_external=True
    )
    _label(conn, "grocery store", "Groceries", 19)
    result = categorizer.train()
    assert "error" in result
    assert categorizer.is_trained is False


def test_force_trains_below_twenty_labels(conn, tmp_path):
    pytest.importorskip("sklearn")
    _label(conn, "grocery store milk", "Groceries", 2)
    _label(conn, "uber ride downtown", "Transport", 2)
    categorizer = ExpenseCategorizer(
        conn=conn, model_path=tmp_path / "cat.pkl", allow_external=True
    )
    result = categorizer.train(force=True)
    assert result["trained"] is True
    assert result["samples"] == 4
    assert result["forced"] is True
    assert categorizer.is_trained is True


def test_force_still_needs_two_categories(conn, tmp_path):
    _label(conn, "grocery store milk", "Groceries", 10)
    categorizer = ExpenseCategorizer(
        conn=conn, model_path=tmp_path / "cat.pkl", allow_external=True
    )
    result = categorizer.train(force=True)
    assert "error" in result
    assert categorizer.is_trained is False


def test_trains_and_predicts_after_twenty_labels(conn, tmp_path):
    pytest.importorskip("sklearn")
    _label(conn, "grocery store milk", "Groceries", 10)
    _label(conn, "uber ride downtown", "Transport", 10)
    categorizer = ExpenseCategorizer(
        conn=conn, model_path=tmp_path / "cat.pkl", allow_external=True
    )
    result = categorizer.train()
    assert result["trained"] is True
    assert result["samples"] == 20
    assert categorizer.is_trained is True

    prediction = categorizer.categorize("grocery store milk")
    assert prediction.source == "model"
    assert prediction.category == "Groceries"
    assert prediction.confidence >= 0.6


def test_low_confidence_falls_back_to_seed(conn, tmp_path):
    _label(conn, "grocery store milk", "Groceries", 20)
    categorizer = ExpenseCategorizer(
        conn=conn, model_path=tmp_path / "cat.pkl", allow_external=True
    )
    categorizer.train()

    weak_model = MagicMock()
    weak_model.predict_proba.return_value = [[0.3, 0.7]]
    weak_model.classes_ = ["Groceries", "Transport"]
    categorizer._model = weak_model
    categorizer._vectorizer = MagicMock()

    result = categorizer.categorize("WHOLE FOODS MARKET")
    assert result.source == "seed"
    assert result.category == "Groceries"


def test_retrain_after_fifty_new_labels(conn, tmp_path):
    pytest.importorskip("sklearn")
    _label(conn, "grocery store milk", "Groceries", 20)
    categorizer = ExpenseCategorizer(
        conn=conn, model_path=tmp_path / "cat.pkl", allow_external=True
    )
    categorizer.train()
    assert categorizer.should_retrain() is False

    _label(conn, "uber ride downtown", "Transport", 50)
    assert categorizer.should_retrain() is True
    result = categorizer.train(force=True)
    assert result["samples"] == 70
    assert categorizer.trained_rows == 70


def test_save_load_roundtrip(conn, tmp_path):
    pytest.importorskip("sklearn")
    _label(conn, "grocery store milk", "Groceries", 20)
    first = ExpenseCategorizer(
        conn=conn, model_path=tmp_path / "cat.pkl", allow_external=True
    )
    first.train()

    second = ExpenseCategorizer(

        conn=conn, model_path=tmp_path / "cat.pkl", allow_external=True

    )
    assert second.is_trained is True
    assert second.trained_rows == 20
    assert second.categorize("grocery store milk").source == "model"


def test_corrupt_model_is_ignored(tmp_path):
    path = tmp_path / "cat.pkl"
    path.write_bytes(b"garbage")
    categorizer = ExpenseCategorizer(model_path=path, allow_external=True)
    assert categorizer.is_trained is False


def test_status_reports_configuration(conn, tmp_path):
    categorizer = ExpenseCategorizer(
        conn=conn, model_path=tmp_path / "cat.pkl", allow_external=True
    )
    status = categorizer.status()
    assert status["trained"] is False
    assert status["confidence_threshold"] == 0.6
    assert status["seed_rules"] >= 50
    assert status["available_labels"] == 0
