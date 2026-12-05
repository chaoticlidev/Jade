"""Expense tracking on top of the signed ``transactions`` table.

The public API keeps expense amounts as positive magnitudes for reports and
display, while the database stores them as negative amounts with
``type='expense'``. Income rows are never included in spending totals.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass


@dataclass
class Expense:
    date: str
    amount: float
    category: str = "Uncategorized"
    description: str = ""
    account: str = ""


class BudgetTracker:
    def __init__(self, conn: sqlite3.Connection, default_category: str = "Uncategorized"):
        self.conn = conn
        self.default_category = default_category

    def add_expense(
        self,
        date: str,
        amount: float,
        category: str | None = None,
        description: str = "",
        account: str = "",
    ) -> None:
        self.conn.execute(
            "INSERT INTO transactions (date, amount, type, category, description, account) "
            "VALUES (?, ?, 'expense', ?, ?, ?)",
            (date, -abs(float(amount)), category or self.default_category, description, account),
        )
        self.conn.commit()

    def list_expenses(self, limit: int = 100) -> list[Expense]:
        cur = self.conn.execute(
            "SELECT date, ABS(amount), category, description, account FROM transactions "
            "WHERE type='expense' ORDER BY date DESC LIMIT ?",
            (limit,),
        )
        return [Expense(*row) for row in cur.fetchall()]

    def spend_by_category(self, month: str | None = None) -> dict:
        if month:
            cur = self.conn.execute(
                "SELECT category, -SUM(amount) FROM transactions "
                "WHERE type='expense' AND date LIKE ? GROUP BY category",
                (f"{month}%",),
            )
        else:
            cur = self.conn.execute(
                "SELECT category, -SUM(amount) FROM transactions "
                "WHERE type='expense' GROUP BY category"
            )
        return {row[0]: row[1] for row in cur.fetchall()}
