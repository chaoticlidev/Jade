"""Natural-language financial queries against the local database."""
from __future__ import annotations

import re
import sqlite3

from .ollama import OllamaClient


class NLQueries:
    def __init__(self, conn: sqlite3.Connection, ollama: OllamaClient | None = None):
        self.conn = conn
        self.ollama = ollama

    def ask(self, question: str) -> str:
        q = question.lower()
        if "spend" in q and ("food" in q or "category" in q):
            m = re.search(r"last month|(\d{4}-\d{2})", q)
            month = m.group(1) if m and "-" in (m.group(1) or "") else None
            cur = self.conn.execute(
                "SELECT category, -SUM(amount) FROM transactions "
                + ("WHERE type='expense' AND date LIKE ? " if month else "WHERE type='expense' ")
                + "GROUP BY category ORDER BY -SUM(amount) DESC",
                (f"{month}%",) if month else (),
            )
            rows = cur.fetchall()
            return "\n".join(f"{cat}: ${amt:,.2f}" for cat, amt in rows) or "No expenses found."
        if "portfolio" in q and ("performance" in q or "ytd" in q):
            cur = self.conn.execute(
                "SELECT symbol, MAX(close), MIN(close) FROM price_history GROUP BY symbol"
            )
            lines = []
            for sym, hi, lo in cur.fetchall():
                lines.append(f"{sym}: high ${hi:,.2f} / low ${lo:,.2f}")
            return "\n".join(lines) or "No price history yet."
        return (
            "I'm not sure how to answer that. Try asking about spending by "
            "category or portfolio performance."
        )
