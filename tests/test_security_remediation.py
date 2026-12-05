"""Tests for the remaining audit remediations."""
from __future__ import annotations

import pytest

from jade.data.importers.csv_importer import csv_restore_field, csv_safe_field
from jade.ml import ExpenseCategorizer, TransactionAnomalyDetector
from jade.redaction import redact_text, redact_url


def test_google_keys_are_redacted():
    text = "key AIzaSyABCDEFGHIJKLMNOPQRSTUVWXYZ1234567 and x-goog-api-key: abcDEF123"
    redacted = redact_text(text)
    assert "AIzaSy" not in redacted
    assert "abcDEF123" not in redacted
    assert "[REDACTED]" in redacted


def test_all_unknown_url_parameters_are_redacted():
    result = redact_url("https://example.test/api?secret=xyz&base=USD")
    assert "xyz" not in result
    assert "base=USD" in result


def test_model_paths_outside_models_dir_rejected(tmp_path):
    path = tmp_path / "models_backup" / "model.pkl"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"data")
    with pytest.raises(PermissionError):
        ExpenseCategorizer(model_path=path)
    with pytest.raises(PermissionError):
        TransactionAnomalyDetector(model_path=path)


def test_csv_formula_neutralization_round_trips():
    value = "=HYPERLINK(\"http://evil.test\")"
    safe = csv_safe_field(value)
    assert safe.startswith("'=")
    assert csv_restore_field(safe) == value
    assert csv_restore_field("'normal") == "'normal"
