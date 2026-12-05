"""Tests for the seven financial metrics."""
from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from jade.metrics import METRIC_NAMES, NO_DATA, FinancialMetrics

NOW = datetime(2026, 6, 15, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def no_configured_income(monkeypatch):
    """Keep these tests independent of the user's saved annual income."""
    monkeypatch.setattr(
        "jade.config.JadeConfig.load",
        lambda: SimpleNamespace(annual_income=0.0),
    )


def test_empty_database_returns_all_seven_keys(conn):
    values = FinancialMetrics(conn, now=lambda: NOW).calculate()
    assert set(values) == set(METRIC_NAMES)
    assert len(METRIC_NAMES) == 7
    assert values["savings_rate"] == NO_DATA
    assert values["emergency_fund_months"] == NO_DATA
    assert values["expense_ratio"] == NO_DATA
    assert values["investment_returns"] == NO_DATA
    assert values["debt_to_income"] == NO_DATA


def test_all_metrics_with_data(conn):
    conn.execute(
        "INSERT INTO transactions (date, amount, type, category) "
        "VALUES ('2026-06-01', 3000.0, 'income', 'Salary')"
    )
    conn.execute(
        "INSERT INTO transactions (date, amount, type, category) "
        "VALUES ('2026-06-02', -1000.0, 'expense', 'Groceries')"
    )
    conn.execute(
        "INSERT INTO portfolio_positions (symbol, quantity, cost_basis) "
        "VALUES ('AAPL', 10, 100.0)"
    )
    conn.execute(
        "INSERT INTO price_history (symbol, timestamp, close) "
        "VALUES ('AAPL', '2026-06-01 00:00:00', 150.0)"
    )
    conn.execute(
        "INSERT INTO debts (name, balance, minimum_payment) VALUES ('Card', 500.0, 100.0)"
    )
    conn.commit()

    values = FinancialMetrics(conn, now=lambda: NOW).calculate()
    assert values["net_worth"] == 3500.0
    assert values["savings_rate"] == 0.6667
    assert values["expense_ratio"] == 0.3333
    assert values["emergency_fund_months"] == 2.0
    assert values["investment_returns"] == 0.5
    assert values["total_debt"] == 500.0
    assert values["debt_to_income"] == 0.0333


def test_status_lists_available_metrics(conn):
    status = FinancialMetrics(conn, now=lambda: NOW).status()
    assert set(status) == {"values", "available", "count"}
    assert "net_worth" in status["available"]
    assert status["count"] == len(status["available"])
