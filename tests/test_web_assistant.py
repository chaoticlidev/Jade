"""Tests for the web assistant API and interface."""
from __future__ import annotations

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from jade.web.app import CSRF_TOKEN


@pytest.fixture
def assistant_client(conn, provider):
    from jade.portfolio import PortfolioStore
    from jade.web.app import CSRF_TOKEN, app

    store = PortfolioStore(conn, provider=provider)
    with patch("jade.web.app.build_context") as mocked, \
         patch("jade.cli.build_context") as mocked_cli:
        mocked.return_value = (conn, store, provider, None)
        mocked_cli.return_value = (conn, store, provider, None)
        app.state.store = store
        app.state.provider = provider
        app.state.conn = conn
        app.state.model_chain = None
        with TestClient(app, headers={"X-Jade-CSRF": CSRF_TOKEN}) as client:
            yield client


def test_lifespan_exposes_model_chain(conn, provider):
    from jade.portfolio import PortfolioStore
    from jade.web.app import app

    store = PortfolioStore(conn, provider=provider)
    cfg = type("Cfg", (), {"model_chain": "configured-chain"})()
    with patch("jade.web.app.build_context") as mocked:
        mocked.return_value = (conn, store, provider, cfg)
        with TestClient(app, headers={"X-Jade-CSRF": CSRF_TOKEN}):
            assert app.state.model_chain == "configured-chain"


def test_empty_question_gets_guidance(conn):
    from jade.ai.assistant import Assistant

    result = Assistant(conn=conn).ask("")
    assert "Ask a question" in result.text


def test_index_has_assistant_sidebar_and_panel(assistant_client):
    html = assistant_client.get("/").text
    assert 'data-view="assistant"' in html
    assert 'id="view-assistant"' in html
    assert 'id="assistant-history"' in html
    assert "Session only" in html


def test_assistant_status_reports_not_configured(assistant_client):
    response = assistant_client.get("/api/assistant/status")
    assert response.status_code == 200
    assert response.json()["label"] == "Not Configured"


def test_ask_endpoint_answers_and_reports_disclaimer(assistant_client, conn):
    conn.execute(
        "INSERT INTO transactions (date, amount, type) VALUES ('2026-01-01', 250.0, 'income')"
    )
    conn.commit()
    response = assistant_client.post("/api/ask", json={"question": "what is my net worth?"})
    assert response.status_code == 200
    data = response.json()
    assert "250.0" in data["answer"]
    assert "Verify it before making financial decisions" in data["answer"]
    assert data["availability_label"] == "Not Configured"


def test_ask_endpoint_blocks_delete(assistant_client):
    response = assistant_client.post("/api/ask", json={"question": "delete my transactions"})
    assert response.status_code == 200
    assert response.json()["blocked"] is True


def test_no_server_side_memory_between_requests(assistant_client, conn):
    conn.execute(
        "INSERT INTO transactions (date, amount, type) VALUES ('2026-01-01', 250.0, 'income')"
    )
    conn.execute(
        "INSERT INTO transactions (date, amount, type) VALUES ('2026-01-02', -20.0, 'expense')"
    )
    conn.commit()
    assistant_client.post("/api/ask", json={"question": "what is my net worth?"})
    second = assistant_client.post("/api/ask", json={"question": "show my income"}).json()
    assert "230.0" not in second["answer"]
    assert "250.0" in second["answer"]
