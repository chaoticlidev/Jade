"""Portfolio tracking: positions, valuation, and the ported ML anomaly detector."""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass


@dataclass
class Position:
    symbol: str
    quantity: float
    cost_basis: float = 0.0
    purchase_date: str | None = None
    portfolio_name: str = "default"


class PortfolioStore:
    def __init__(self, conn: sqlite3.Connection, provider=None):
        self.conn = conn
        self.provider = provider

    # ---- CRUD -------------------------------------------------------------
    def add_position(
        self,
        symbol: str,
        quantity: float,
        cost_basis: float = 0.0,
        purchase_date: str | None = None,
        portfolio_name: str = "default",
    ) -> None:
        self.conn.execute(
            """INSERT INTO portfolio_positions
               (symbol, quantity, cost_basis, purchase_date, portfolio_name)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(symbol, portfolio_name)
               DO UPDATE SET quantity=excluded.quantity,
                             cost_basis=excluded.cost_basis,
                             purchase_date=excluded.purchase_date""",
            (symbol, quantity, cost_basis, purchase_date, portfolio_name),
        )
        self.conn.commit()

    def remove_position(self, symbol: str, portfolio_name: str = "default") -> None:
        self.conn.execute(
            "DELETE FROM portfolio_positions WHERE symbol=? AND portfolio_name=?",
            (symbol, portfolio_name),
        )
        self.conn.commit()

    def list_positions(self, portfolio_name: str = "default") -> list[Position]:
        cur = self.conn.execute(
            "SELECT symbol, quantity, cost_basis, purchase_date, portfolio_name "
            "FROM portfolio_positions WHERE portfolio_name=?",
            (portfolio_name,),
        )
        return [Position(*row) for row in cur.fetchall()]

    def add_watch(self, symbol: str, name: str = "default") -> None:
        self.conn.execute(
            "INSERT OR IGNORE INTO watchlists (symbol, name) VALUES (?, ?)",
            (symbol, name),
        )
        self.conn.commit()

    def remove_watch(self, symbol: str, name: str = "default") -> None:
        self.conn.execute(
            "DELETE FROM watchlists WHERE symbol=? AND name=?",
            (symbol, name),
        )
        self.conn.commit()

    def list_watchlist(self, name: str = "default") -> list[str]:
        cur = self.conn.execute(
            "SELECT symbol FROM watchlists WHERE name=?", (name,)
        )
        return [row[0] for row in cur.fetchall()]

    # ---- Valuation --------------------------------------------------------
    def value(self, portfolio_name: str = "default") -> dict:
        """Compute current value and gain/loss for each position."""
        rows = []
        total_value = 0.0
        total_cost = 0.0
        for pos in self.list_positions(portfolio_name):
            price = 0.0
            prev = 0.0
            if self.provider:
                try:
                    q = self.provider.get_quote(pos.symbol)
                    price = q.get("price", 0.0)
                    prev = q.get("previous_close", price)
                except Exception:  # noqa: BLE001
                    price = prev = 0.0
            value = price * pos.quantity
            cost = pos.cost_basis * pos.quantity
            change = price - prev
            change_pct = (change / prev * 100) if prev else 0.0
            total_value += value
            total_cost += cost
            rows.append(
                {
                    "symbol": pos.symbol,
                    "quantity": pos.quantity,
                    "price": price,
                    "value": value,
                    "cost_basis": pos.cost_basis,
                    "gain_loss": value - cost,
                    "change": change,
                    "change_percent": change_pct,
                }
            )
        total_gain = total_value - total_cost
        total_gain_pct = (total_gain / total_cost * 100) if total_cost else 0.0
        return {
            "positions": rows,
            "total_value": total_value,
            "total_cost": total_cost,
            "total_gain": total_gain,
            "total_gain_percent": total_gain_pct,
        }

    def save_price(self, symbol: str, quote: dict) -> None:
        self.conn.execute(
            """INSERT OR REPLACE INTO price_history
               (symbol, timestamp, close, volume, source)
               VALUES (?, datetime('now'), ?, ?, ?)""",
            (symbol, quote.get("price", 0.0), quote.get("volume", 0.0), quote.get("source", "")),
        )
        self.conn.commit()

    # ---- Ported ML anomaly detector (Z-score volume analysis) -------------
    def check_volume_anomaly(self, symbol: str) -> dict | None:
        """Port of ml_sandbox.check_volume_anomaly using the provider history."""
        if not self.provider:
            return None
        hist = self.provider.get_history(symbol, period="1mo")
        if not hist or len(hist) < 5:
            return None
        volumes = [h["volume"] for h in hist]
        today_vol = volumes[-1]
        avg_vol = sum(volumes) / len(volumes)
        variance = sum((v - avg_vol) ** 2 for v in volumes) / len(volumes)
        std_dev = variance ** 0.5
        z_score = 0.0 if std_dev == 0 else (today_vol - avg_vol) / std_dev
        return {
            "ticker": symbol,
            "today_vol": int(today_vol),
            "avg_vol": int(avg_vol),
            "z_score": round(z_score, 2),
            "is_anomaly": z_score > 2.0,
        }
