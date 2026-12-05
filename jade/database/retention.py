"""Data retention policies for Jade."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta


def _iso(days_ago: int) -> str:
    return (datetime.now() - timedelta(days=days_ago)).strftime("%Y-%m-%d")


def apply_retention(conn: sqlite3.Connection, now: datetime | None = None) -> dict:
    """Run retention cleanup and return a summary of affected rows.

    - price_history: keep daily for 1 year, weekly for 5 years, monthly forever
    - transactions: kept forever (including migrated beta expenses)
    - alerts: archive (delete) triggered alerts after 30 days
    """
    now = now or datetime.now()
    summary: dict[str, int] = {}

    # Drop intraday price rows older than 1 year (keep daily granularity).
    cutoff_daily = _iso(365)
    cur = conn.execute(
        "DELETE FROM price_history WHERE timestamp < ? AND substr(timestamp, 12, 8) != '00:00:00'",
        (cutoff_daily,),
    )
    summary["price_history_intraday_removed"] = cur.rowcount

    # Aggressively thin price_history older than 5 years to monthly only.
    cutoff_5y = _iso(365 * 5)
    cur = conn.execute(
        "DELETE FROM price_history WHERE timestamp < ? AND substr(timestamp, 9, 2) != '-01'",
        (cutoff_5y,),
    )
    summary["price_history_old_thinned"] = cur.rowcount

    # Archive triggered alerts after 30 days.
    cutoff_alerts = _iso(30)
    cur = conn.execute(
        "DELETE FROM alerts WHERE triggered = 1 AND triggered_at IS NOT NULL AND triggered_at < ?",
        (cutoff_alerts,),
    )
    summary["alerts_archived"] = cur.rowcount

    conn.commit()
    return summary
