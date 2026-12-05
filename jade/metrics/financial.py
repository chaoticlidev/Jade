"""Seven headline financial metrics with graceful empty-data handling."""
from __future__ import annotations

import sqlite3
from datetime import datetime
from typing import Any

from ..ai.tools import get_net_worth
from ..debt import DebtTracker

NO_DATA = "no data"

METRIC_NAMES: tuple[str, ...] = (
    "net_worth",
    "savings_rate",
    "emergency_fund_months",
    "expense_ratio",
    "investment_returns",
    "total_debt",
    "debt_to_income",
)


class FinancialMetrics:
    """Calculate metrics from local transactions, holdings, and debts."""

    def __init__(self, conn: sqlite3.Connection, now: datetime | None = None):
        self.conn = conn
        self._now = now or datetime.now

    @staticmethod
    def _table_exists(name: str, conn: sqlite3.Connection) -> bool:
        row = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
        ).fetchone()
        return row is not None

    def _monthly_totals(self) -> tuple[float, float]:
        month = self._now().strftime("%Y-%m")
        income = self.conn.execute(
            "SELECT COALESCE(SUM(amount), 0.0) FROM transactions "
            "WHERE type='income' AND date LIKE ?",
            (f"{month}%",),
        ).fetchone()[0]
        expenses = self.conn.execute(
            "SELECT COALESCE(-SUM(amount), 0.0) FROM transactions "
            "WHERE type='expense' AND date LIKE ?",
            (f"{month}%",),
        ).fetchone()[0]
        return float(income or 0.0), float(expenses or 0.0)

    def _cash(self) -> float:
        row = self.conn.execute(
            "SELECT COALESCE(SUM(amount), 0.0) FROM transactions"
        ).fetchone()
        return float(row[0] or 0.0)

    def calculate(self) -> dict[str, Any]:
        """Return all seven metrics, using ``'no data'`` when undefined."""
        from ..config import JadeConfig

        cfg = JadeConfig.load()
        income, expenses = self._monthly_totals()
        annual = cfg.annual_income if cfg.annual_income > 0 else None
        monthly_income = (annual / 12) if annual else income
        worth = get_net_worth(self.conn, {})
        result: dict[str, Any] = {name: NO_DATA for name in METRIC_NAMES}

        result["net_worth"] = round(float(worth["net_worth"]), 2)

        if monthly_income > 0:
            result["savings_rate"] = round((monthly_income - expenses) / monthly_income, 4)
            result["expense_ratio"] = round(expenses / monthly_income, 4)
        cash = self._cash()
        if expenses > 0:
            result["emergency_fund_months"] = round(cash / expenses, 2)

        cost_row = self.conn.execute(
            "SELECT COALESCE(SUM(quantity * cost_basis), 0.0) FROM portfolio_positions"
        ).fetchone()
        cost = float(cost_row[0] or 0.0)
        if cost > 0:
            value = float(worth["investments"])
            result["investment_returns"] = round((value - cost) / cost, 4)

        if self._table_exists("debts", self.conn):
            tracker = DebtTracker(self.conn)
            summary = tracker.summary(annual_income=annual or (income * 12 if income > 0 else None))
            result["total_debt"] = float(summary["total_debt"])
            if summary["debt_to_income"] is not None:
                result["debt_to_income"] = round(float(summary["debt_to_income"]), 4)

        return result

    def status(self) -> dict[str, Any]:
        """Return metric values plus the available metric names."""
        values = self.calculate()
        available = [name for name, value in values.items() if value != NO_DATA]
        return {"values": values, "available": available, "count": len(available)}
