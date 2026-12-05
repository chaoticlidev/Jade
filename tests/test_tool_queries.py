"""Tests that read-only tools query the real schema correctly."""
from __future__ import annotations

from jade.ai.tool_validator import ToolValidator


def _seed(conn):
    conn.execute(
        "INSERT INTO transactions (date, amount, type, category, description, account) "
        "VALUES ('2026-01-01', 1000.0, 'income', 'Salary', 'Pay', 'Checking')"
    )
    for date, amount, category in (
        ("2026-01-02", -50.0, "Food"),
        ("2026-01-03", -30.0, "Transport"),
        ("2026-02-01", -20.0, "Food"),
    ):
        conn.execute(
            "INSERT INTO transactions (date, amount, type, category) "
            "VALUES (?, ?, 'expense', ?)",
            (date, amount, category),
        )
    conn.execute(
        "INSERT INTO portfolio_positions (symbol, quantity, cost_basis) "
        "VALUES ('AAPL', 10, 100.0)"
    )
    conn.execute(
        "INSERT INTO portfolio_positions (symbol, quantity, cost_basis) "
        "VALUES ('GOOGL', 2, 2000.0)"
    )
    conn.execute(
        "INSERT INTO price_history (symbol, timestamp, close) "
        "VALUES ('AAPL', '2026-01-01 00:00:00', 120.0)"
    )
    conn.execute(
        "INSERT INTO price_history (symbol, timestamp, close) "
        "VALUES ('AAPL', '2026-02-01 00:00:00', 150.0)"
    )
    conn.execute(
        "INSERT INTO price_history (symbol, timestamp, close) "
        "VALUES ('GOOGL', '2026-02-01 00:00:00', 210.0)"
    )
    conn.commit()


def test_get_net_worth_combines_market_value_and_cash(conn):
    _seed(conn)
    result = ToolValidator().run_named("get_net_worth", {}, conn)
    assert result.success is True
    # 10 AAPL at 150 + 2 GOOGL at 210 = 1920; cash 1000 - 50 - 30 - 20 = 900.
    assert result.data["net_worth"] == 2820.0
    assert result.data["investments"] == 1920.0
    assert result.data["cash"] == 900.0


def test_get_net_worth_uses_cost_basis_without_prices(conn):
    conn.execute(
        "INSERT INTO portfolio_positions (symbol, quantity, cost_basis) "
        "VALUES ('CASHFUND', 5, 20.0)"
    )
    conn.execute(
        "INSERT INTO transactions (date, amount, type) VALUES ('2026-01-01', 10.0, 'income')"
    )
    conn.commit()
    result = ToolValidator().run_named("get_net_worth", {}, conn)
    assert result.data["net_worth"] == 110.0


def test_get_net_worth_respects_as_of(conn):
    _seed(conn)
    result = ToolValidator().run_named("get_net_worth", {"as_of": "2026-01-02"}, conn)
    assert result.data["cash"] == 950.0


def test_get_expenses_returns_positive_amounts(conn):
    _seed(conn)
    result = ToolValidator().run_named("get_expenses", {}, conn)
    assert result.success is True
    assert len(result.data) == 3
    assert all(row["amount"] > 0 for row in result.data)
    assert result.data[0]["date"] == "2026-02-01"


def test_get_expenses_filters_by_category_and_month(conn):
    _seed(conn)
    result = ToolValidator().run_named(
        "get_expenses", {"category": "Food", "month": "2026-01"}, conn
    )
    assert [row["amount"] for row in result.data] == [50.0]


def test_get_income_and_spending_by_category(conn):
    _seed(conn)
    income = ToolValidator().run_named("get_income", {}, conn)
    assert [row["amount"] for row in income.data] == [1000.0]

    spending = ToolValidator().run_named("get_spending_by_category", {"month": "2026-01"}, conn)
    assert {row["category"]: row["total"] for row in spending.data} == {
        "Food": 50.0,
        "Transport": 30.0,
    }


def test_get_positions_and_watchlist(conn):
    _seed(conn)
    conn.execute("INSERT INTO watchlists (symbol, name) VALUES ('TSLA', 'default')")
    conn.commit()
    positions = ToolValidator().run_named("get_positions", {}, conn)
    assert [row["symbol"] for row in positions.data] == ["AAPL", "GOOGL"]
    watchlist = ToolValidator().run_named("get_watchlist", {}, conn)
    assert [row["symbol"] for row in watchlist.data] == ["TSLA"]


def test_absent_tables_return_empty_arrays(conn):
    validator = ToolValidator()
    for name in ("get_debts", "get_wishlists", "get_goals"):
        result = validator.run_named(name, {}, conn)
        assert result.success is True
        assert result.data == []


def test_history_and_portfolio_value(conn):
    _seed(conn)
    assert ToolValidator().run_named("get_net_worth_history", {}, conn).data == []
    value = ToolValidator().run_named("get_portfolio_value", {}, conn).data
    assert value == {"total_value": 1920.0, "positions": 2}
