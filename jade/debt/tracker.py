"""Debt balances and debt-to-income calculation."""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass


@dataclass(frozen=True)
class Debt:
    id: int
    name: str
    creditor: str
    balance: float
    interest_rate: float
    minimum_payment: float
    due_date: str


class DebtTracker:
    """CRUD and summary helpers over the ``debts`` table."""

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def add(
        self,
        name: str,
        balance: float,
        creditor: str = "",
        interest_rate: float = 0.0,
        minimum_payment: float = 0.0,
        due_date: str = "",
    ) -> int:
        cur = self.conn.execute(
            "INSERT INTO debts (name, creditor, balance, interest_rate, "
            "minimum_payment, due_date) VALUES (?, ?, ?, ?, ?, ?)",
            (
                name,
                creditor,
                float(balance),
                float(interest_rate),
                float(minimum_payment),
                due_date,
            ),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def list(self, include_paid: bool = False, limit: int = 100) -> list[Debt]:
        where = "" if include_paid else "WHERE paid_off = 0 "
        cur = self.conn.execute(
            "SELECT id, name, creditor, balance, interest_rate, minimum_payment, "
            f"COALESCE(due_date, '') FROM debts {where}ORDER BY id LIMIT ?",
            (limit,),
        )
        return [
            Debt(
                id=int(row[0]),
                name=str(row[1]),
                creditor=str(row[2] or ""),
                balance=float(row[3]),
                interest_rate=float(row[4] or 0.0),
                minimum_payment=float(row[5] or 0.0),
                due_date=str(row[6] or ""),
            )
            for row in cur.fetchall()
        ]

    def summary(self, annual_income: float | None = None) -> dict[str, float | int | None]:
        """Return totals and an optional debt-to-income ratio."""
        row = self.conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(balance), 0.0), "
            "COALESCE(SUM(minimum_payment), 0.0) FROM debts WHERE paid_off = 0"
        ).fetchone()
        count = int(row[0] or 0)
        total = float(row[1] or 0.0)
        monthly_payments = float(row[2] or 0.0)
        ratio: float | None = None
        if annual_income and annual_income > 0:
            ratio = round((monthly_payments * 12) / float(annual_income), 4)
        return {
            "count": count,
            "total_debt": round(total, 2),
            "monthly_payments": round(monthly_payments, 2),
            "annual_income": float(annual_income) if annual_income is not None else None,
            "debt_to_income": ratio,
        }
