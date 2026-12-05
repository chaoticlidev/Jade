"""Net worth components from local data and user-maintained asset buckets."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from typing import Any

from ..ai.tools import get_net_worth


def asset_values(conn: sqlite3.Connection) -> dict[str, float]:
    """Return manually maintained asset buckets by name."""
    rows = conn.execute("SELECT name, value FROM assets").fetchall()
    return {str(row[0]): float(row[1] or 0.0) for row in rows}


def net_worth_breakdown(conn: sqlite3.Connection) -> dict[str, Any]:
    """Return net worth split into cash, investments, and manual buckets."""
    worth = get_net_worth(conn, {})
    buckets = asset_values(conn)
    real_estate = buckets.get("Real Estate", 0.0)
    retirement = buckets.get("Retirement", 0.0)
    other = sum(
        value
        for name, value in buckets.items()
        if name not in {"Real Estate", "Retirement"}
    )
    cash = float(worth["cash"])
    investments = float(worth["investments"])
    total = cash + investments + real_estate + retirement + other
    return {
        "net_worth": round(total, 2),
        "cash": round(cash, 2),
        "investments": round(investments, 2),
        "real_estate": round(real_estate, 2),
        "retirement": round(retirement, 2),
        "other": round(other, 2),
        "assets": buckets,
    }


def record_snapshot(conn: sqlite3.Connection) -> dict[str, Any]:
    """Store today's calculated net worth as a snapshot, replacing same-day rows."""
    breakdown = net_worth_breakdown(conn)
    today = datetime.now().strftime("%Y-%m-%d")
    conn.execute("DELETE FROM net_worth_snapshots WHERE date = ?", (today,))
    conn.execute(
        "INSERT INTO net_worth_snapshots (date, total_value, breakdown_json) "
        "VALUES (?, ?, ?)",
        (today, breakdown["net_worth"], json.dumps(breakdown, sort_keys=True)),
    )
    conn.commit()
    return breakdown
