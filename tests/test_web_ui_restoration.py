"""Tests for the restored and expanded web dashboard."""
from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from jade.config import JadeConfig
from jade.database.connection import init_schema
from jade.portfolio import PortfolioStore
from jade.web.app import CSRF_TOKEN, app


@pytest.fixture
def ui_client(conn, provider, tmp_path, monkeypatch):
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setenv("JADE_KEYSTORE_PASSPHRASE", "test-master-passphrase")
    store = PortfolioStore(conn, provider=provider)
    app.state.store = store
    app.state.provider = provider
    app.state.conn = conn
    with patch("jade.web.app.build_context") as mocked:
        mocked.return_value = (conn, store, provider, None)
        with TestClient(app, headers={"X-Jade-CSRF": CSRF_TOKEN}) as client:
            yield client


def test_schema_version_three_and_wishlist_category(conn):
    from jade.database.models import SCHEMA_VERSION

    assert SCHEMA_VERSION == 3
    columns = [row[1] for row in conn.execute("PRAGMA table_info(wishlists)").fetchall()]
    assert "category" in columns


def test_assets_and_net_worth_summary(ui_client, conn):
    real_estate = ui_client.put(
        "/api/assets", json={"name": "Real Estate", "value": 200000}
    )
    retirement = ui_client.put(
        "/api/assets", json={"name": "Retirement", "value": 50000}
    )
    assert real_estate.status_code == 200
    assert retirement.status_code == 200
    summary = ui_client.get("/api/net-worth/summary").json()
    assert summary["real_estate"] == 200000.0
    assert summary["retirement"] == 50000.0
    assert summary["net_worth"] >= 250000.0

    conn.execute(
        "INSERT INTO transactions (date, amount, type) VALUES ('2026-01-01', 100.0, 'income')"
    )
    conn.commit()
    snapshot = ui_client.post("/api/net-worth/snapshot")
    assert snapshot.status_code == 200
    history = ui_client.get("/api/net-worth").json()
    assert len(history) == 1
    assert "cash" in history[0]["breakdown_json"]


def test_subscription_crud_and_types(ui_client):
    assert ui_client.post("/api/subscription-types", json={"name": "Membership"}).status_code == 200
    types = ui_client.get("/api/subscription-types").json()
    assert "Membership" in types

    response = ui_client.post(
        "/api/subscriptions",
        json={
            "merchant": "Netflix",
            "category": "Entertainment",
            "type": "Membership",
            "cadence": "monthly",
            "per_charge": 15.0,
            "charges": 10,
            "last_charged": "2026-01-01",
            "status": "active",
        },
    )
    assert response.status_code == 200
    rows = ui_client.get("/api/subscriptions").json()
    assert rows[0]["annual"] == 180.0
    assert rows[0]["total_paid"] == 150.0

    item_id = rows[0]["id"]
    assert ui_client.delete(f"/api/subscriptions/{item_id}").status_code == 200
    assert ui_client.get("/api/subscriptions").json() == []


def test_wishlist_crud_export_and_category(ui_client):
    response = ui_client.post(
        "/api/wishlists",
        json={
            "list_name": "Christmas",
            "item": "Airpods 5",
            "category": "Electronics",
            "price": 150.0,
            "url": "www.apple.com/airpods-5",
        },
    )
    assert response.status_code == 200
    rows = ui_client.get("/api/wishlists").json()
    assert rows[0]["category"] == "Electronics"
    item_id = rows[0]["id"]
    assert ui_client.put(f"/api/wishlists/{item_id}", json={"bought": True}).status_code == 200
    exported = ui_client.get("/api/wishlists/export").text
    assert "list_name,item,category,price,url,status" in exported
    assert "Airpods 5" in exported
    assert ui_client.delete(f"/api/wishlists/{item_id}").status_code == 200


def test_settings_ai_routes(ui_client):
    with patch("keyring.set_password", side_effect=RuntimeError("no keyring")):
        saved = ui_client.post(
            "/api/settings/ai/key", json={"provider": "openai", "key": "secret-key-123"}
        )
    assert saved.status_code == 200
    settings = ui_client.get("/api/settings/ai").json()
    openai = next(p for p in settings["providers"] if p["name"] == "openai")
    assert openai["configured"] is True
    assert "secret-key-123" not in str(settings)

    selected = ui_client.put(
        "/api/settings/ai/selection",
        json={"provider": "anthropic", "model": "claude-3-5-haiku-latest"},
    )
    assert selected.status_code == 200
    cfg = JadeConfig.load()
    assert cfg.ai_provider == "anthropic"
    assert cfg.ai_model == "claude-3-5-haiku-latest"

    with patch("keyring.delete_password", side_effect=RuntimeError("no keyring")):
        assert ui_client.delete("/api/settings/ai/key/openai").status_code == 200


def test_configured_model_reaches_provider(tmp_path, monkeypatch):
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    from jade.cli import build_model_chain
    from jade.config import (
        JadeConfig,
        default_config_path,
        load_config_document,
        set_setting,
        write_config_document,
    )

    data = load_config_document()
    set_setting(data, "ai.provider", "openrouter")
    set_setting(data, "ai.model", "baidu/ernie-5.5-flash-preview:free")
    write_config_document(default_config_path(), data)

    cfg = JadeConfig.load()
    chain = build_model_chain(cfg)
    assert chain.providers[0].name == "openrouter"
    assert chain.providers[0].model == "baidu/ernie-5.5-flash-preview:free"


def test_scikit_learn_is_a_core_dependency():
    import tomllib

    root = Path(__file__).resolve().parent.parent
    data = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    core = " ".join(data["project"]["dependencies"])
    assert "scikit-learn" in core
    assert "scikit-learn" not in " ".join(data["project"]["optional-dependencies"]["ml"])


def test_income_setting_feeds_debt_and_metrics(ui_client, conn):
    conn.execute(
        "INSERT INTO transactions (date, amount, type, category) "
        "VALUES ('2026-11-01', 5000.0, 'income', 'Salary')"
    )
    conn.execute(
        "INSERT INTO debts (name, balance, minimum_payment) "
        "VALUES ('Card', 1000.0, 100.0)"
    )
    conn.commit()
    updated = ui_client.put(
        "/api/settings/income", json={"annual_income": 60000.0}
    )
    assert updated.status_code == 200
    assert ui_client.get("/api/settings/income").json()["annual_income"] == 60000.0
    assert ui_client.get("/api/debt/summary").json()["debt_to_income"] == 0.02
    metrics = ui_client.get("/api/metrics").json()
    assert metrics["debt_to_income"] == 0.02
    assert isinstance(metrics["savings_rate"], float)


def test_anomaly_api_trains_and_checks(ui_client, conn):
    assert ui_client.get("/api/anomalies/status").json()["label"] == "Not trained"
    assert ui_client.post(
        "/api/anomalies/check", json={"amount": 500, "category": "Groceries"}
    ).status_code == 400
    for index in range(30):
        conn.execute(
            "INSERT INTO transactions (date, amount, type, category) "
            "VALUES (?, ?, 'expense', 'Groceries')",
            (f"2026-01-{index + 1:02d}", -(20.0 + index),),
        )
    conn.commit()
    trained = ui_client.post("/api/anomalies/train")
    assert trained.status_code == 200
    assert trained.json()["samples"] == 30
    large = ui_client.post(
        "/api/anomalies/check", json={"amount": 500, "category": "Groceries"}
    ).json()
    small = ui_client.post(
        "/api/anomalies/check", json={"amount": 50, "category": "Groceries"}
    ).json()
    assert large["anomaly"] is True
    assert small["anomaly"] is False


def test_allocation_uses_local_prices(ui_client, conn):
    conn.execute(
        "INSERT INTO portfolio_positions (symbol, quantity, cost_basis) "
        "VALUES ('AAPL', 10, 100)"
    )
    conn.execute(
        "INSERT INTO price_history (symbol, timestamp, close) "
        "VALUES ('AAPL', '2026-01-01 00:00:00', 150)"
    )
    conn.commit()
    data = ui_client.get("/api/portfolio/analytics").json()
    assert data["allocation"] == [{"symbol": "AAPL", "allocation_percent": 100.0}]


def test_settings_key_save_reports_locked_store(ui_client, monkeypatch):
    import keyring

    monkeypatch.delenv("JADE_KEYSTORE_PASSPHRASE", raising=False)
    with patch("keyring.set_password", side_effect=keyring.errors.NoKeyringError), \
         patch("keyring.get_password", side_effect=keyring.errors.NoKeyringError):
        response = ui_client.post(
            "/api/settings/ai/key", json={"provider": "openai", "key": "secret"}
        )
    assert response.status_code == 400
    assert response.json()["detail"] == "Key store is locked"


def test_portfolio_history_endpoint(ui_client, conn):
    init_schema(conn)
    conn.execute(
        "INSERT INTO portfolio_positions (symbol, quantity, cost_basis) "
        "VALUES ('AAPL', 10, 100)"
    )
    conn.execute(
        "INSERT INTO price_history (symbol, timestamp, close) "
        "VALUES ('AAPL', '2026-01-01 00:00:00', 150)"
    )
    conn.commit()
    rows = ui_client.get("/api/portfolio/history").json()
    assert rows == [{"date": "2026-01-01 00:00:00", "value": 1500.0}]


def test_index_html_has_restored_charts_and_controls(ui_client):
    html = ui_client.get("/").text
    assert "Insights &amp; Suggestions" not in html
    for element in (
        "dash-monthly-chart", "dash-performance-chart", "dash-alloc",
        "spend-merchants-chart", "spend-category-chart", "nw-history-chart",
        "subscriptions-table", "subscription-types", "ai-settings",
        "wishlist-tab-name", "wishlist-tab-object", "anomaly-status",
        "dash-net-worth-meta", "dash-subs-meta",
    ):
        assert 'id="' + element + '"' in html
    assert "By Item" in html
    assert "By Object" not in html
    assert 'id="f-ai-model" list="ai-model-options"' in html
    assert 'value="${escapeHtml(data.model || \'\')}"' in html
    assert 'id="insight-health"' in html
    assert 'id="income-annual"' in html
    assert "Clear session" in html
    assert "svgLineChart" in html
    assert "svgBarChart" in html
    assert "svgPieChart" in html
    assert "scrollbar-width: thin" in html
    assert ".sidebar { " in html and "overflow-y: auto" in html
    assert "sidebar-overlay" not in html
