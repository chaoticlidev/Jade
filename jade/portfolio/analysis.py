"""Portfolio performance analytics (returns, Sharpe, drawdown)."""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass


@dataclass
class PerformanceMetrics:
    daily_return: float = 0.0
    weekly_return: float = 0.0
    monthly_return: float = 0.0
    sharpe: float = 0.0
    max_drawdown: float = 0.0


class PortfolioAnalytics:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def _closes(self, symbol: str) -> list[float]:
        cur = self.conn.execute(
            "SELECT close FROM price_history WHERE symbol=? ORDER BY timestamp ASC",
            (symbol,),
        )
        return [row[0] for row in cur.fetchall()]

    @staticmethod
    def _returns(closes: list[float]) -> list[float]:
        out = []
        for i in range(1, len(closes)):
            if closes[i - 1]:
                out.append((closes[i] - closes[i - 1]) / closes[i - 1])
        return out

    def metrics(self, symbol: str) -> PerformanceMetrics:
        closes = self._closes(symbol)
        if len(closes) < 2:
            return PerformanceMetrics()
        rets = self._returns(closes)
        n = len(rets)
        daily = sum(rets) / n if n else 0.0
        weekly = daily * 5
        monthly = daily * 21

        mean = daily
        var = sum((r - mean) ** 2 for r in rets) / n if n else 0.0
        std = var ** 0.5
        sharpe = (mean / std * (252 ** 0.5)) if std else 0.0

        peak = closes[0]
        max_dd = 0.0
        for c in closes:
            if c > peak:
                peak = c
            dd = (peak - c) / peak if peak else 0.0
            max_dd = max(max_dd, dd)

        return PerformanceMetrics(
            daily_return=daily,
            weekly_return=weekly,
            monthly_return=monthly,
            sharpe=sharpe,
            max_drawdown=max_dd,
        )

    def allocation(self, value_dict: dict) -> list[dict]:
        total = value_dict.get("total_value", 0.0) or 0.0
        out = []
        for pos in value_dict.get("positions", []):
            pct = (pos["value"] / total * 100) if total else 0.0
            out.append({"symbol": pos["symbol"], "allocation_percent": round(pct, 1)})
        out.sort(key=lambda x: x["allocation_percent"], reverse=True)
        return out
