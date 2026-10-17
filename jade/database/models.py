"""SQLAlchemy-free raw-SQL schema definitions for Jade."""
from __future__ import annotations

SCHEMA_VERSION = 1

SCHEMA_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS portfolio_positions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        symbol TEXT NOT NULL,
        quantity REAL NOT NULL,
        cost_basis REAL DEFAULT 0,
        purchase_date TEXT,
        portfolio_name TEXT NOT NULL DEFAULT 'default',
        created_at TEXT DEFAULT (datetime('now')),
        UNIQUE(symbol, portfolio_name)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS price_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        symbol TEXT NOT NULL,
        timestamp TEXT NOT NULL,
        open REAL, high REAL, low REAL, close REAL, volume REAL,
        source TEXT,
        UNIQUE(symbol, timestamp)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS expenses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        date TEXT NOT NULL,
        amount REAL NOT NULL,
        category TEXT DEFAULT 'Uncategorized',
        description TEXT,
        account TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS alerts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        symbol TEXT NOT NULL,
        condition TEXT NOT NULL,
        threshold REAL,
        channel TEXT DEFAULT 'terminal',
        triggered INTEGER DEFAULT 0,
        created_at TEXT DEFAULT (datetime('now')),
        triggered_at TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS net_worth_snapshots (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        date TEXT NOT NULL,
        total_value REAL,
        breakdown_json TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS watchlists (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        symbol TEXT NOT NULL,
        name TEXT DEFAULT 'default',
        added_date TEXT DEFAULT (datetime('now')),
        UNIQUE(symbol, name)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_price_history_symbol ON price_history(symbol)",
    "CREATE INDEX IF NOT EXISTS idx_expenses_date ON expenses(date)",
    "CREATE INDEX IF NOT EXISTS idx_positions_portfolio ON portfolio_positions(portfolio_name)",
]
