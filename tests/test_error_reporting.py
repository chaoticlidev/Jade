"""Tests for local-only error reporting."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from unittest.mock import patch

from jade.error_reporting import ErrorReporter, redact_secrets


def _reporter(tmp_path):
    return ErrorReporter(
        errors_dir=tmp_path / "errors",
        now=lambda: datetime(2026, 11, 30, 12, 34, 56, tzinfo=timezone.utc),
    )


def test_report_uses_expected_filename(tmp_path):
    path = _reporter(tmp_path).report(RuntimeError("boom"))
    assert path.parent == tmp_path / "errors"
    assert re.fullmatch(r"error_\d{8}_\d{6}\.json", path.name)


def test_report_contains_traceback_and_context(tmp_path):
    try:
        raise ValueError("bad value")
    except ValueError as exc:
        path = _reporter(tmp_path).report(exc, {"source": "test"})
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["type"] == "ValueError"
    assert "ValueError: bad value" in payload["traceback"]
    assert payload["context"] == {"source": "test"}
    assert payload["version"] == "1.0"


def test_report_redacts_credentials(tmp_path):
    try:
        raise RuntimeError("request failed with Bearer abcDEF123 and OPENAI_API_KEY=secret-key-123")
    except RuntimeError as exc:
        path = _reporter(tmp_path).report(exc)
    text = path.read_text(encoding="utf-8")
    assert "abcDEF123" not in text
    assert "secret-key-123" not in text
    assert "[REDACTED]" in text


def test_redact_secrets_handles_telegram_token():
    assert "123:ABC" not in redact_secrets("bot123:ABC failed")


def test_report_never_uses_network(tmp_path):
    with patch("requests.get") as get, patch("requests.post") as post:
        _reporter(tmp_path).report(RuntimeError("offline"))
    get.assert_not_called()
    post.assert_not_called()


def test_global_hook_can_be_installed_and_restored(tmp_path):
    import sys

    original = sys.excepthook
    reporter = _reporter(tmp_path)
    reporter.install_global_hook()
    assert sys.excepthook is not original
    reporter.restore_global_hook()
    assert sys.excepthook is original
