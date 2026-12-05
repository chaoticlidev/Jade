"""Telegram failures must never expose the bot token."""
from __future__ import annotations

from unittest.mock import MagicMock

from jade.alerts.channels.terminal import (
    redact_token,
    safe_error_message,
    send_telegram,
)


def test_redact_token_removes_only_the_secret():
    assert redact_token("bot123:abc failed", "123:abc") == "bot[REDACTED] failed"
    assert redact_token("nothing to hide") == "nothing to hide"


def test_safe_error_message_scrubs_token():
    error = RuntimeError("url contains bot999:SECRET here")
    assert "SECRET" not in safe_error_message(error, "999:SECRET")


def test_send_telegram_failure_does_not_raise_or_log_token(tmp_path):
    import structlog

    from jade.logging_setup import configure_logging, read_logs

    sink = configure_logging(tmp_path / "logs.sqlite")
    try:
        session = MagicMock()
        session.post.side_effect = RuntimeError("failed with bot111:TOKEN in url")
        assert send_telegram("hi", token="111:TOKEN", chat_id="42", session=session) is False
        rows = read_logs(tmp_path / "logs.sqlite")
        rendered = str(rows)
        assert "111:TOKEN" not in rendered
        assert rows[0]["event"] == "telegram.send_failed"
        assert rows[0]["context"]["error_type"] == "RuntimeError"
    finally:
        sink.close()
        structlog.reset_defaults()


def test_send_telegram_without_credentials_returns_false():
    assert send_telegram("hi", token="", chat_id="42") is False
