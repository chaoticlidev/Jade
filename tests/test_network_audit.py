"""Tests for the network audit module (AuditedSession, redaction, whitelist).

All tests use monkeypatch/tmp_path to avoid writing to the real home dir
and to reset the module-level logger between tests.
"""
from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest


# ── Helper to get a fresh audit module with patched home ─────────────────────

@pytest.fixture
def audit_module(monkeypatch, tmp_path):
    """Return a freshly-loaded jade.network.audit module with home patched to tmp_path."""
    monkeypatch.setattr("jade.network.audit.Path.home", lambda: tmp_path)
    import importlib
    from jade.network import audit as mod

    importlib.reload(mod)
    return mod


# ── is_allowed ───────────────────────────────────────────────────────────────

def test_is_allowed_yahoo(audit_module):
    assert audit_module.is_allowed("query1.finance.yahoo.com") is True
    assert audit_module.is_allowed("query2.finance.yahoo.com") is True


def test_is_allowed_alphavantage(audit_module):
    assert audit_module.is_allowed("www.alphavantage.co") is True
    assert audit_module.is_allowed("api.alphavantage.co") is True


def test_is_allowed_localhost(audit_module):
    assert audit_module.is_allowed("localhost") is True
    assert audit_module.is_allowed("127.0.0.1") is True


def test_is_allowed_telegram(audit_module):
    assert audit_module.is_allowed("api.telegram.org") is True


def test_is_allowed_blocked(audit_module):
    assert audit_module.is_allowed("evil.example.com") is False
    assert audit_module.is_allowed("malware.net") is False
    assert audit_module.is_allowed("unknown.domain.org") is False


def test_is_allowed_subdomain(audit_module):
    """Subdomains of allowed domains should also be allowed."""
    assert audit_module.is_allowed("sub.api.alphavantage.co") is True


def test_is_allowed_empty_string(audit_module):
    assert audit_module.is_allowed("") is False


# ── _extract_domain ──────────────────────────────────────────────────────────

def test_extract_domain(audit_module):
    assert audit_module._extract_domain("https://query1.finance.yahoo.com/v8/finance/chart/AAPL") == "query1.finance.yahoo.com"
    assert audit_module._extract_domain("http://localhost:11434/api/chat") == "localhost"


def test_extract_domain_invalid_url(audit_module):
    assert audit_module._extract_domain("not-a-url") == ""


# ── _redact_url ──────────────────────────────────────────────────────────────

def test_redact_url_apikey(audit_module):
    url = "https://www.alphavantage.co/query?apikey=SECRET123&function=GLOBAL_QUOTE"
    result = audit_module._redact_url(url)
    assert "SECRET123" not in result
    # urlencode encodes [REDACTED] as %5BREDACTED%5D
    assert "REDACTED" in result
    assert "apikey" in result


def test_redact_url_telegram_bot_token(audit_module):
    url = "https://api.telegram.org/bot123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11/sendMessage"
    result = audit_module._redact_url(url)
    assert "bot123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11" not in result
    assert "bot[REDACTED]" in result


def test_redact_url_api_key(audit_module):
    url = "https://api.example.com/data?api_key=my_secret_key&foo=bar"
    result = audit_module._redact_url(url)
    assert "my_secret_key" not in result
    assert "REDACTED" in result


def test_redact_url_token_param(audit_module):
    url = "https://api.example.com/data?token=sensitive&other=value"
    result = audit_module._redact_url(url)
    assert "sensitive" not in result
    assert "REDACTED" in result


def test_redact_url_no_secrets(audit_module):
    url = "https://query1.finance.yahoo.com/v8/finance/chart/AAPL"
    result = audit_module._redact_url(url)
    assert result == url  # No change


def test_redact_url_empty(audit_module):
    assert audit_module._redact_url("") == ""


def test_redact_url_key_param(audit_module):
    """'key' query param should also be redacted."""
    url = "https://api.example.com/data?key=my_key_value"
    result = audit_module._redact_url(url)
    assert "my_key_value" not in result
    assert "REDACTED" in result


# ── AuditedSession ───────────────────────────────────────────────────────────

def test_audited_session_logs_request(audit_module, tmp_path):
    """AuditedSession should log requests to the audit file."""
    session = audit_module.AuditedSession(enforce_whitelist=False)
    mock_resp = MagicMock()
    with patch.object(session, "send", return_value=mock_resp):
        resp = session.get("https://query1.finance.yahoo.com/v8/finance/chart/AAPL")
    assert resp is mock_resp

    log_file = tmp_path / ".jade" / "network_audit.log"
    assert log_file.exists()
    content = log_file.read_text(encoding="utf-8")
    assert "GET" in content
    assert "query1.finance.yahoo.com" in content


def test_audited_session_enforce_whitelist_blocks(audit_module):
    """enforce_whitelist=True should raise PermissionError for non-whitelisted domains."""
    session = audit_module.AuditedSession(enforce_whitelist=True)
    mock_resp = MagicMock()
    with patch.object(session, "send", return_value=mock_resp):
        with pytest.raises(PermissionError) as exc:
            session.get("https://evil.example.com/malware")
    assert "non-whitelisted" in str(exc.value)


def test_audited_session_allowed_domain_no_error(audit_module):
    """Allowed domains should not raise PermissionError even with enforce_whitelist=True."""
    session = audit_module.AuditedSession(enforce_whitelist=True)
    mock_resp = MagicMock()
    with patch.object(session, "send", return_value=mock_resp):
        resp = session.get("https://query1.finance.yahoo.com/v8/finance/chart/AAPL")
    assert resp is not None


def test_audited_session_post(audit_module):
    """POST requests should also be logged."""
    session = audit_module.AuditedSession(enforce_whitelist=False)
    mock_resp = MagicMock()
    with patch.object(session, "send", return_value=mock_resp):
        resp = session.post("https://api.telegram.org/bot123:abc/sendMessage", json={"text": "hi"})
    assert resp is not None


def test_audited_session_redacts_in_log(audit_module, tmp_path):
    """Secrets should be redacted in the audit log entry."""
    session = audit_module.AuditedSession(enforce_whitelist=False)
    mock_resp = MagicMock()
    with patch.object(session, "send", return_value=mock_resp):
        session.get("https://www.alphavantage.co/query?apikey=MY_SECRET_KEY&function=GLOBAL_QUOTE")

    log_file = tmp_path / ".jade" / "network_audit.log"
    content = log_file.read_text(encoding="utf-8")
    assert "MY_SECRET_KEY" not in content
    assert "REDACTED" in content


# ── get_audited_session ──────────────────────────────────────────────────────

def test_get_audited_session_false(audit_module):
    """get_audited_session(enabled=False) should return an AuditedSession with logging disabled."""
    import requests

    session = audit_module.get_audited_session(enabled=False)
    assert isinstance(session, requests.Session)
    assert isinstance(session, audit_module.AuditedSession)


def test_get_audited_session_true(audit_module):
    """get_audited_session(enabled=True) should return an AuditedSession."""
    session = audit_module.get_audited_session(enabled=True)
    assert isinstance(session, audit_module.AuditedSession)


# ── log_request ──────────────────────────────────────────────────────────────

def test_log_request_writes_file(audit_module, tmp_path):
    """log_request should write to the audit log file."""
    audit_module.log_request("GET", "https://query1.finance.yahoo.com/test")
    log_file = tmp_path / ".jade" / "network_audit.log"
    assert log_file.exists()
    content = log_file.read_text(encoding="utf-8")
    assert "GET" in content
    assert "query1.finance.yahoo.com" in content


def test_log_request_unwhitelisted(audit_module, tmp_path):
    """Unwhitelisted requests should include a warning flag in the log."""
    audit_module.log_request("POST", "https://evil.com/hack")
    log_file = tmp_path / ".jade" / "network_audit.log"
    content = log_file.read_text(encoding="utf-8")
    assert "UNWHITELISTED" in content


def test_log_request_with_redaction(audit_module, tmp_path):
    """log_request should redact secrets before writing."""
    audit_module.log_request("GET", "https://api.telegram.org/bot123:ABC/secret")
    log_file = tmp_path / ".jade" / "network_audit.log"
    content = log_file.read_text(encoding="utf-8")
    assert "bot123:ABC" not in content
    assert "bot[REDACTED]" in content
