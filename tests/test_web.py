"""Tests for the FastAPI web app (jade/web/app.py).

Uses FastAPI's TestClient (httpx under the stack).  The ``build_context``
call is mocked so no real network / filesystem is hit.
"""
from __future__ import annotations

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def web_app(conn, provider):
    """Create a FastAPI test app with app.state pre-set (skip lifespan).

    We disable the lifespan by using the app without lifespan context,
    then manually set the required state.
    """
    from jade.portfolio import PortfolioStore

    store = PortfolioStore(conn, provider=provider)

    # Patch both the module-level attribute in jade.cli AND the pre-existing
    # references in the route modules (which may already be loaded from a
    # previous test).
    # portfolio.py imports build_context *inside* its function (lazy import),
    # so patching jade.cli.build_context covers it.
    # expenses.py imports build_context at module level — if the module is
    # already cached from a previous test we must patch it directly too.
    # web/app.py has its own build_context import at module level.
    with patch("jade.web.app.build_context") as mock_bc, \
         patch("jade.cli.build_context") as mock_cli, \
         patch("jade.web.routes.expenses.build_context", create=True) as mock_re:

        mock_bc.return_value = (conn, store, provider, None)
        mock_cli.return_value = (conn, store, provider, None)
        mock_re.return_value = (conn, store, provider, None)

        from jade.web.app import app

        # Manually set state that lifespan would normally set
        app.state.store = store
        app.state.provider = provider
        app.state.conn = conn

        yield app


@pytest.fixture
def client(web_app):
    """FastAPI TestClient bound to the test app."""
    with TestClient(web_app) as c:
        yield c


@pytest.fixture
def seeded_client(conn, provider):
    """TestClient with seeded portfolio positions and expenses."""
    from jade.budget import BudgetTracker
    from jade.portfolio import PortfolioStore

    store = PortfolioStore(conn, provider=provider)
    store.add_position("AAPL", 10, 150.0)
    store.add_position("GOOGL", 5, 2000.0)

    tracker = BudgetTracker(conn)
    tracker.add_expense("2024-06-01", 50.0, "Food", "Pizza")
    tracker.add_expense("2024-06-02", 30.0, "Transport", "Uber ride")

    with patch("jade.web.app.build_context") as mock_bc, \
         patch("jade.cli.build_context") as mock_cli, \
         patch("jade.web.routes.expenses.build_context", create=True) as mock_re:

        mock_bc.return_value = (conn, store, provider, None)
        mock_cli.return_value = (conn, store, provider, None)
        mock_re.return_value = (conn, store, provider, None)

        from jade.web.app import CSRF_TOKEN, app
        app.state.store = store
        app.state.provider = provider
        app.state.conn = conn

        with TestClient(app, headers={"X-Jade-CSRF": CSRF_TOKEN}) as c:
            yield c


# ── Index ────────────────────────────────────────────────────────────────────

def test_index_returns_200(client):
    """GET / should return 200."""
    response = client.get("/")
    assert response.status_code == 200


def test_index_content_type_html(client):
    """GET / should serve HTML."""
    response = client.get("/")
    assert "text/html" in response.headers["content-type"]


# ── API endpoints ────────────────────────────────────────────────────────────

def test_api_portfolio(seeded_client):
    """GET /api/portfolio returns portfolio value dict."""
    response = seeded_client.get("/api/portfolio")
    assert response.status_code == 200
    data = response.json()
    assert "total_value" in data
    assert "positions" in data
    # AAPL 10 shares at $100 + GOOGL 5 shares at $100 = $1500
    assert data["total_value"] == 1500.0


def test_api_portfolio_empty(client):
    """GET /api/portfolio with no positions should return empty data."""
    response = client.get("/api/portfolio")
    assert response.status_code == 200
    data = response.json()
    assert data["total_value"] == 0.0
    assert data["positions"] == []


def test_api_expenses(seeded_client):
    """GET /api/expenses returns list of expenses."""
    response = seeded_client.get("/api/expenses")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 2
    for expense in data:
        assert "date" in expense
        assert "amount" in expense
        assert "category" in expense


def test_api_expenses_empty(client):
    """GET /api/expenses with no expenses returns empty list."""
    response = client.get("/api/expenses")
    assert response.status_code == 200
    data = response.json()
    assert data == []


def test_api_net_worth(seeded_client):
    """GET /api/net-worth returns list of snapshots."""
    response = seeded_client.get("/api/net-worth")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)


# ── Router mounting ──────────────────────────────────────────────────────────

def test_routers_mounted(client):
    """Verify that the portfolio and expenses routers are mounted."""
    from jade.web.app import app

    def mounted_paths(routes):
        paths = set()
        for route in routes:
            if getattr(route, "path", None):
                paths.add(route.path)
            # Recent FastAPI versions wrap included routers in an object that
            # has no .path; the real routes live on original_router.
            original = getattr(route, "original_router", None)
            if original is not None:
                paths.update(mounted_paths(original.routes))
        return paths

    paths = mounted_paths(app.routes)
    assert "/api/portfolio" in paths
    assert "/api/expenses" in paths
    assert "/" in paths
    # The /api/net-worth endpoint is tracked separately; it is not mounted yet.
