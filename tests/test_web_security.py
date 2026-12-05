"""Regression tests for the security audit remediations."""
from __future__ import annotations

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from jade.portfolio import PortfolioStore
from jade.web.app import CSP_NONCE, CSRF_TOKEN, app


@pytest.fixture
def client(conn, provider):
    store = PortfolioStore(conn, provider=provider)
    with patch("jade.web.app.build_context") as mocked:
        mocked.return_value = (conn, store, provider, None)
        with TestClient(app, headers={"X-Jade-CSRF": CSRF_TOKEN}) as test_client:
            yield test_client


def test_index_uses_nonce_and_security_headers(client):
    response = client.get("/")
    assert response.status_code == 200
    assert f"nonce-{CSP_NONCE}" in response.headers["content-security-policy"]
    assert f'nonce="{CSP_NONCE}"' in response.text
    assert response.headers["x-frame-options"] == "DENY"


def test_docs_endpoints_are_disabled(client):
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path).status_code == 404


def test_unknown_host_rejected(client):
    response = client.get("/", headers={"host": "attacker.example"})
    assert response.status_code == 400


def test_foreign_origin_rejected(client):
    response = client.get(
        "/", headers={"origin": "https://attacker.example"}
    )
    assert response.status_code == 403


def test_same_origin_on_non_default_port_accepted(client):
    response = client.get(
        "/",
        headers={"host": "testserver:9000", "origin": "http://testserver:9000"},
    )
    assert response.status_code == 200


def test_origin_from_different_port_rejected(client):
    response = client.get(
        "/",
        headers={"host": "testserver:8000", "origin": "http://testserver:9000"},
    )
    assert response.status_code == 403


def test_cross_site_fetch_rejected(client):
    response = client.get("/", headers={"sec-fetch-site": "cross-site"})
    assert response.status_code == 403


def test_state_changing_request_requires_csrf(conn, provider):
    store = PortfolioStore(conn, provider=provider)
    with patch("jade.web.app.build_context") as mocked:
        mocked.return_value = (conn, store, provider, None)
        with TestClient(app) as raw_client:
            response = raw_client.post(
                "/api/ask", json={"question": "what is my net worth?"}
            )
    assert response.status_code == 403


def test_input_length_ceiling(client):
    assert client.post("/api/ask", json={"question": "x" * 2001}).status_code == 422
    assert client.get("/api/expenses", params={"limit": 2000}).status_code == 422
