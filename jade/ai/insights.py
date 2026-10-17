"""AI-powered insights from portfolio data."""
from __future__ import annotations

import sqlite3

from .ollama import OllamaClient


class Insights:
    def __init__(self, conn: sqlite3.Connection, ollama: OllamaClient | None = None):
        self.conn = conn
        self.ollama = ollama

    def summarize_portfolio(self) -> str:
        cur = self.conn.execute(
            "SELECT symbol, COUNT(*) FROM price_history GROUP BY symbol"
        )
        symbols = [row[0] for row in cur.fetchall()]
        base = f"Tracking {len(symbols)} symbols: {', '.join(symbols)}."
        if self.ollama is not None:
            try:
                return self.ollama.complete(
                    f"Give a brief, friendly financial insight about this portfolio: {base}"
                )
            except Exception:  # noqa: BLE001
                pass
        return base
