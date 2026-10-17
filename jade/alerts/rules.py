"""Alert rule evaluation."""
from __future__ import annotations

import sqlite3


class AlertRules:
    """Evaluate price conditions against a quote dict."""

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def add_rule(
        self, symbol: str, condition: str, threshold: float, channel: str = "terminal"
    ) -> None:
        self.conn.execute(
            "INSERT INTO alerts (symbol, condition, threshold, channel) VALUES (?, ?, ?, ?)",
            (symbol, condition, threshold, channel),
        )
        self.conn.commit()

    def remove_rule(self, rule_id: int) -> None:
        self.conn.execute("DELETE FROM alerts WHERE id=?", (rule_id,))
        self.conn.commit()

    def remove_rules_for_symbol(self, symbol: str) -> None:
        self.conn.execute("DELETE FROM alerts WHERE symbol=?", (symbol,))
        self.conn.commit()

    def list_rules(self) -> list[dict]:
        cur = self.conn.execute(
            "SELECT id, symbol, condition, threshold, channel, triggered FROM alerts"
        )
        cols = ("id", "symbol", "condition", "threshold", "channel", "triggered")
        return [dict(zip(cols, row)) for row in cur.fetchall()]

    def evaluate(self, quote: dict) -> list[dict]:
        """Return the list of rules that fired for the given quote."""
        fired = []
        price = quote.get("price", 0.0)
        for rule in self.list_rules():
            if rule["symbol"] != quote.get("symbol"):
                continue
            if rule["triggered"]:
                continue
            cond = rule["condition"]
            threshold = rule["threshold"] or 0.0
            hit = False
            if cond == "above" and price > threshold:
                hit = True
            elif cond == "below" and price < threshold:
                hit = True
            elif cond == "pct_change":
                prev = quote.get("previous_close", price) or price
                if prev:
                    pct = (price - prev) / prev * 100
                    if abs(pct) >= threshold:
                        hit = True
            elif cond == "volume_spike":
                if quote.get("z_score", 0) >= threshold:
                    hit = True
            if hit:
                fired.append(rule)
        return fired

    def mark_triggered(self, rule_id: int) -> None:
        from datetime import datetime

        self.conn.execute(
            "UPDATE alerts SET triggered=1, triggered_at=? WHERE id=?",
            (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), rule_id),
        )
        self.conn.commit()
