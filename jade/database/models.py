"""Raw-SQL schema definitions for Jade public v1.0.

Version 1 is the beta (``expenses``) schema. Version 2 is the public schema,
where spending lives in ``transactions`` as signed rows: expenses are negative
amounts with ``type='expense'`` and income is positive with ``type='income'``.
"""
from __future__ import annotations

# Internal database schema version, independent of the application version.
BETA_SCHEMA_VERSION = 1
SCHEMA_VERSION = 3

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
    CREATE TABLE IF NOT EXISTS transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        date TEXT NOT NULL,
        amount REAL NOT NULL,
        type TEXT NOT NULL DEFAULT 'expense' CHECK (type IN ('expense', 'income')),
        category TEXT DEFAULT 'Uncategorized',
        description TEXT,
        account TEXT,
        created_at TEXT DEFAULT (datetime('now'))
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
    """
    CREATE TABLE IF NOT EXISTS debts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        creditor TEXT DEFAULT '',
        balance REAL NOT NULL,
        interest_rate REAL DEFAULT 0,
        minimum_payment REAL DEFAULT 0,
        due_date TEXT,
        paid_off INTEGER DEFAULT 0,
        created_at TEXT DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS wishlists (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        list_name TEXT NOT NULL,
        item TEXT NOT NULL,
        price REAL DEFAULT 0,
        category TEXT DEFAULT 'Uncategorized',
        url TEXT DEFAULT '',
        status TEXT DEFAULT 'wanted',
        created_at TEXT DEFAULT (datetime('now')),
        UNIQUE(list_name, item)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS assets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        value REAL DEFAULT 0,
        updated_at TEXT DEFAULT (datetime('now')),
        UNIQUE(name)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS subscription_types (
        name TEXT PRIMARY KEY
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS subscriptions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        merchant TEXT NOT NULL,
        category TEXT DEFAULT 'Uncategorized',
        type TEXT DEFAULT 'Subscription',
        cadence TEXT DEFAULT 'monthly',
        per_charge REAL DEFAULT 0,
        charges INTEGER DEFAULT 0,
        last_charged TEXT,
        status TEXT DEFAULT 'active',
        created_at TEXT DEFAULT (datetime('now'))
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_debts_active ON debts(paid_off)
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_wishlists_name ON wishlists(list_name)
    """,
    "CREATE INDEX IF NOT EXISTS idx_price_history_symbol ON price_history(symbol)",
    "CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions(date)",
    "CREATE INDEX IF NOT EXISTS idx_transactions_type ON transactions(type)",
    "CREATE INDEX IF NOT EXISTS idx_positions_portfolio ON portfolio_positions(portfolio_name)",
]
