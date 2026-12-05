"""Tests that SecureSession is enforced by default in Phase 1."""
from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import requests

from jade.config import DEFAULT_ALLOWED_HOSTS, JadeConfig
from jade.network import (
    ALLOWED_DOMAINS,
    BlockedRequestError,
    SecureAuditedSession,
)


def test_finance_yahoo_is_allowlisted_everywhere():
    assert "finance.yahoo.com" in ALLOWED_DOMAINS
    assert "finance.yahoo.com" in DEFAULT_ALLOWED_HOSTS
    assert "api.groq.com" in ALLOWED_DOMAINS
    assert "api.ant-ling.com" in ALLOWED_DOMAINS
    toml_text = (
        Path(__file__).parent.parent / "config" / "jade.toml"
    ).read_text(encoding="utf-8")
    assert "finance.yahoo.com" in toml_text


def test_secure_audited_session_blocks_bad_host_before_logging(tmp_path):
    session = SecureAuditedSession(
        allowed_hosts=["openai.com"], audit_log_path=tmp_path / "audit.log"
    )
    with patch.object(requests.Session, "request") as transport:
        with pytest.raises(BlockedRequestError):
            session.get("https://" + "evil-openai.com" + "/v1")
    transport.assert_not_called()
    assert not (tmp_path / "audit.log").exists()


def test_secure_audited_session_logs_allowed_request(tmp_path):
    session = SecureAuditedSession(
        allowed_hosts=["www.alphavantage.co"], audit_log_path=tmp_path / "audit.log"
    )
    with patch.object(requests.Session, "request", return_value=MagicMock()):
        session.get("https://www.alphavantage.co/query")
    assert (tmp_path / "audit.log").exists()


def test_build_context_supplies_secure_session_to_providers():
    from jade.cli import build_context

    cfg = JadeConfig.load()
    cfg.db_path = ":memory:"
    cfg.keystore_path = "~/.jade/keys.enc"
    cfg.ai_cost_path = "~/.jade/costs.json"

    with patch("jade.cli.get_connection") as connect, \
         patch("jade.cli.init_schema"), \
         patch("jade.cli.KeyManager") as keys, \
         patch("jade.cli.build_model_chain", return_value=MagicMock()), \
         patch("jade.ai.providers.CostTracker"):
        keys.return_value.get.return_value = ""
        connect.return_value = MagicMock()
        _, _, manager, returned_cfg = build_context(cfg)

    assert isinstance(returned_cfg.model_chain, MagicMock)
    sessions = [provider._session for provider in manager.providers]
    assert sessions
    assert all(isinstance(session, SecureAuditedSession) for session in sessions)
