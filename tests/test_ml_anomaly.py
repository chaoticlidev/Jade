"""Tests for the Isolation Forest volume anomaly detector.

Uses ``pytest.importorskip("sklearn")`` so tests are skipped when scikit-learn
is not installed, rather than failing at collection time.
"""
from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest


# ── Training ─────────────────────────────────────────────────────────────────

def test_train_not_enough_data(monkeypatch, tmp_path):
    """train() should return error when fewer than 10 data points."""
    pytest.importorskip("sklearn")
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    from jade.ml.anomaly import VolumeAnomalyDetector

    det = VolumeAnomalyDetector("AAPL")
    result = det.train([100, 200, 300])  # Only 3 points
    assert "error" in result
    assert "Not enough data" in result["error"]


def test_train_empty_list(monkeypatch, tmp_path):
    """train() with empty list should return error."""
    pytest.importorskip("sklearn")
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    from jade.ml.anomaly import VolumeAnomalyDetector

    det = VolumeAnomalyDetector("AAPL")
    result = det.train([])
    assert "error" in result
    assert result["samples"] == 0


def test_train_all_zero_or_nan(monkeypatch, tmp_path):
    """train() with all zeros/NaN should return error after filtering."""
    pytest.importorskip("sklearn")
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    import math
    from jade.ml.anomaly import VolumeAnomalyDetector

    det = VolumeAnomalyDetector("AAPL")
    volumes = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, float("nan"), float("nan")]
    result = det.train(volumes)
    assert "error" in result


def test_train_success(monkeypatch, tmp_path):
    """train() with enough clean data should succeed."""
    pytest.importorskip("sklearn")
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    from jade.ml.anomaly import VolumeAnomalyDetector

    det = VolumeAnomalyDetector("AAPL")
    volumes = [1000 + i * 10 for i in range(30)]
    result = det.train(volumes)
    assert "error" not in result
    assert result["samples"] == 30
    assert result["symbol"] == "AAPL"
    assert result["contamination"] == 0.05


# ── is_trained ───────────────────────────────────────────────────────────────

def test_is_trained_false(monkeypatch, tmp_path):
    pytest.importorskip("sklearn")
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    from jade.ml.anomaly import VolumeAnomalyDetector

    det = VolumeAnomalyDetector("AAPL")
    assert det.is_trained is False


def test_is_trained_true(monkeypatch, tmp_path):
    pytest.importorskip("sklearn")
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    from jade.ml.anomaly import VolumeAnomalyDetector

    det = VolumeAnomalyDetector("AAPL")
    det.train([1000 + i * 10 for i in range(30)])
    assert det.is_trained is True


# ── predict ──────────────────────────────────────────────────────────────────

def test_predict_without_training(monkeypatch, tmp_path):
    """predict() before training should return not anomalous."""
    pytest.importorskip("sklearn")
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    from jade.ml.anomaly import VolumeAnomalyDetector

    det = VolumeAnomalyDetector("AAPL")
    result = det.predict(1_500_000)
    assert result["anomaly"] is False
    assert result["trained"] is False


def test_predict_after_training(monkeypatch, tmp_path):
    """predict() after training should return a valid result."""
    pytest.importorskip("sklearn")
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    from jade.ml.anomaly import VolumeAnomalyDetector

    det = VolumeAnomalyDetector("AAPL")
    det.train([1000 + i * 10 for i in range(30)])
    result = det.predict(1_500_000)
    assert "anomaly" in result
    assert "score" in result
    assert result["trained"] is True


# ── Save / Load round-trip ──────────────────────────────────────────────────

def test_save_load_roundtrip(monkeypatch, tmp_path):
    """Save a model and load it back."""
    pytest.importorskip("sklearn")
    from jade.ml.anomaly import VolumeAnomalyDetector

    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    det = VolumeAnomalyDetector("AAPL")
    det.train([1000 + i * 10 for i in range(30)])
    det.save()

    # Create new detector — should load from disk
    det2 = VolumeAnomalyDetector("AAPL")
    assert det2.is_trained is True
    result = det2.predict(1_500_000)
    assert "anomaly" in result
    assert result["trained"] is True


def test_save_without_training_noop(monkeypatch, tmp_path):
    """save() without training should not crash."""
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    from jade.ml.anomaly import VolumeAnomalyDetector

    det = VolumeAnomalyDetector("AAPL")
    det.save()  # Should be a no-op


# ── Path validation (security) ───────────────────────────────────────────────

def test_model_path_outside_jade_raises_permission_error(monkeypatch, tmp_path):
    """Loading a model from outside ~/.jade/models/ should raise PermissionError."""
    import pickle
    from jade.ml.anomaly import VolumeAnomalyDetector

    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)

    # Write a model file outside the allowed directory
    bad_path = tmp_path / "evil_model.pkl"
    bad_path.write_bytes(pickle.dumps({"dummy": True}))

    # The detector expects its model at ~/.jade/models/volume_anomaly_AAPL.pkl
    # Since we patched home, the model path will be tmp_path/.jade/models/
    # We need to make the _load method fail by putting a file outside that dir
    # and then pointing the model_path there.
    det = VolumeAnomalyDetector("EVIL")
    # Manually set the model path to outside the models dir
    det._model_path = bad_path
    # The _load() in __init__ already ran, so force reload
    with pytest.raises(PermissionError) as exc:
        det._load()
    assert "outside ~/.jade/models/" in str(exc.value)


# ── from_history class method ────────────────────────────────────────────────

def test_from_history(monkeypatch, tmp_path):
    """from_history should create, train, save and return a detector."""
    pytest.importorskip("sklearn")
    from jade.ml.anomaly import VolumeAnomalyDetector

    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    volumes = [1000 + i * 10 for i in range(30)]
    det = VolumeAnomalyDetector.from_history("AAPL", volumes)
    assert det.is_trained
    assert det.symbol == "AAPL"

    # Verify it was saved
    model_path = tmp_path / ".jade" / "models" / "volume_anomaly_AAPL.pkl"
    assert model_path.exists()


# ── __init__ with corrupted pickle ───────────────────────────────────────────

def test_load_corrupted_pickle(monkeypatch, tmp_path):
    """Loading a corrupted pickle should not crash — model stays None."""
    from jade.ml.anomaly import VolumeAnomalyDetector

    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    # Create a corrupted model file
    model_dir = tmp_path / ".jade" / "models"
    model_dir.mkdir(parents=True, exist_ok=True)
    bad_file = model_dir / "volume_anomaly_AAPL.pkl"
    bad_file.write_text("NOT A VALID PICKLE")

    det = VolumeAnomalyDetector("AAPL")
    assert det.is_trained is False  # Corrupted file → None
