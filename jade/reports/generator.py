"""Report generation for portfolio, spending, net worth, and tax summary."""
from __future__ import annotations

import sqlite3


class ReportGenerator:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def portfolio_performance(self) -> dict:
        cur = self.conn.execute(
            "SELECT symbol, COUNT(*) AS points, MAX(close), MIN(close) "
            "FROM price_history GROUP BY symbol"
        )
        rows = {}
        for symbol, points, high, low in cur.fetchall():
            rows[symbol] = {"data_points": points, "high": high, "low": low}
        return rows

    def monthly_spending(self, month: str) -> list[tuple]:
        cur = self.conn.execute(
            "SELECT category, -SUM(amount) FROM transactions "
            "WHERE type='expense' AND date LIKE ? GROUP BY category",
            (f"{month}%",),
        )
        return cur.fetchall()

    def net_worth(self) -> list[dict]:
        cur = self.conn.execute(
            "SELECT date, total_value, breakdown_json FROM net_worth_snapshots ORDER BY date"
        )
        cols = ("date", "total_value", "breakdown_json")
        return [dict(zip(cols, row)) for row in cur.fetchall()]

    def tax_summary(self, year: str) -> dict:
        # For now, aggregate expenses by category for the given year.
        cur = self.conn.execute(
            "SELECT category, -SUM(amount) FROM transactions "
            "WHERE type='expense' AND date LIKE ? GROUP BY category",
            (f"{year}%",),
        )
        return {row[0]: row[1] for row in cur.fetchall()}
