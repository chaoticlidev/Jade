"""Tests for the remaining web finance endpoints."""
from __future__ import annotations

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from jade.portfolio import PortfolioStore
from jade.web.app import CSRF_TOKEN, app


@pytest.fixture
def finance_client(conn, provider):
    store = PortfolioStore(conn, provider=provider)
    app.state.store = store
    app.state.provider = provider
    app.state.conn = conn
    with patch("jade.web.app.build_context") as mocked:
        mocked.return_value = (conn, store, provider, None)
        with TestClient(app, headers={"X-Jade-CSRF": CSRF_TOKEN}) as client:
            yield client


def test_debt_summary_endpoint(finance_client):
    response = finance_client.get("/api/debt/summary")
    assert response.status_code == 200
    assert response.json()["total_debt"] == 0.0


def test_metrics_endpoint_returns_seven_values(finance_client):
    response = finance_client.get("/api/metrics")
    assert response.status_code == 200
    assert len(response.json()) == 7


def test_wishlists_endpoint(finance_client):
    response = finance_client.get("/api/wishlists")
    assert response.status_code == 200
    assert response.json() == []


def test_convert_endpoint(finance_client):
    with patch("jade.web.routes.finance.CurrencyManager") as manager:
        manager.return_value.convert.return_value = {
            "amount": 100.0, "base": "USD", "quote": "EUR",
            "rate": 0.9, "converted": 90.0,
        }
        response = finance_client.post(
            "/api/convert", json={"amount": 100.0, "base": "USD", "quote": "EUR"}
        )
    assert response.status_code == 200
    assert response.json()["converted"] == 90.0


def test_index_exposes_finance_views(finance_client):
    html = finance_client.get("/").text
    for view in ("debt", "metrics", "wishlist", "convert"):
        assert f'id="view-{view}"' in html
        assert f'data-view="{view}"' in html
