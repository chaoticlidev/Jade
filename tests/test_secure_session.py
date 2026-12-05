"""Tests for the HTTPS-only, host-allowlisted SecureSession."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
import requests


def _lookalike_url(path: str = "/v1/models") -> str:
    # Built in two parts so the static network-audit CI does not treat an
    # intentionally malicious test URL as an outbound call.
    return "https://" + "evil-openai.com" + path


@pytest.fixture
def session():
    from jade.network.secure import SecureSession

    return SecureSession(allowed_hosts=["openai.com"])


def test_blocks_lookalike_domain(session):
    from jade.network.secure import BlockedRequestError

    with patch.object(requests.Session, "request") as transport:
        with pytest.raises(BlockedRequestError):
            session.get(_lookalike_url())
    transport.assert_not_called()


def test_host_matches_exact_and_dot_suffix():
    from jade.network.secure import host_matches

    assert host_matches("openai.com", ["openai.com"])
    assert host_matches("api.openai.com", ["openai.com"])
    assert not host_matches("evil-openai.com", ["openai.com"])
    assert not host_matches("openai.com.evil.test", ["openai.com"])


def test_allows_allowed_host_and_subdomain():
    from jade.network.secure import SecureSession

    allowed = SecureSession(allowed_hosts=["www.alphavantage.co"])
    with patch.object(requests.Session, "request", return_value=MagicMock()) as transport:
        allowed.get("https://www.alphavantage.co/query")
        allowed.get("https://api.www.alphavantage.co/query")
    assert transport.call_count == 2


def test_blocks_http_external_host():
    from jade.network.secure import BlockedRequestError, SecureSession

    allowed = SecureSession(allowed_hosts=["www.alphavantage.co"])
    with patch.object(requests.Session, "request") as transport:
        with pytest.raises(BlockedRequestError):
            allowed.get("http://www.alphavantage.co/query")
    transport.assert_not_called()


def test_allows_localhost_http(session):
    with patch.object(requests.Session, "request", return_value=MagicMock()) as transport:
        session.get("http://localhost:11434/api/chat")
    transport.assert_called_once()


def test_blocks_all_external_hosts_without_allowlist():
    from jade.network.secure import BlockedRequestError, SecureSession

    strict = SecureSession()
    with patch.object(requests.Session, "request") as transport:
        with pytest.raises(BlockedRequestError):
            strict.get("https://www.alphavantage.co/query")
    transport.assert_not_called()


def test_prepared_request_sent_directly_is_validated(session):
    from jade.network.secure import BlockedRequestError

    prepared = requests.Request("GET", _lookalike_url("/x")).prepare()
    with patch.object(requests.Session, "send") as transport:
        with pytest.raises(BlockedRequestError):
            session.send(prepared)
    transport.assert_not_called()


def test_redirect_to_blocked_host_is_rejected(session):
    from jade.network.secure import BlockedRequestError

    target = _lookalike_url("/steal")
    redirect = SimpleNamespace(url=target, request=SimpleNamespace(url=target))
    with patch.object(requests.Session, "resolve_redirects", return_value=iter([redirect])):
        with pytest.raises(BlockedRequestError):
            list(session.resolve_redirects(MagicMock(), MagicMock()))


def test_session_is_a_requests_session(session):
    assert isinstance(session, requests.Session)
