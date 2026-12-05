"""Read-only tools exposed to the AI layer.

Every tool is a pure function of a SQLite connection plus validated arguments.
Handlers return only JSON-serializable dicts and lists, so results can be
passed straight to a model or rendered in a UI without additional mapping.
"""
from __future__ import annotations

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

ToolHandler = Callable[[sqlite3.Connection, dict[str, Any]], Any]


@dataclass(frozen=True)
class ToolParameter:
    """One named argument accepted by a tool."""

    name: str
    type: type
    required: bool = False
    default: Any = None
    description: str = ""

    @property
    def has_default(self) -> bool:
        return self.default is not None


@dataclass(frozen=True)
class ToolSpec:
    """Schema plus implementation for one read-only tool."""

    name: str
    description: str
    parameters: tuple[ToolParameter, ...]
    handler: ToolHandler
    read_only: bool = True

    @property
    def parameter_names(self) -> frozenset[str]:
        return frozenset(parameter.name for parameter in self.parameters)


def _table_exists(conn: sqlite3.Connection, name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
    ).fetchone()
    return row is not None


def _rows(cur: sqlite3.Cursor) -> list[dict[str, Any]]:
    return [dict(row) for row in cur.fetchall()]


def _latest_price_expression(alias: str = "p") -> str:
    """Return a SQL expression for the most recent recorded close of a symbol."""
    return (
        "(SELECT ph.close FROM price_history AS ph "
        f"WHERE ph.symbol = {alias}.symbol ORDER BY ph.timestamp DESC LIMIT 1)"
    )


def _investment_value(conn: sqlite3.Connection) -> float:
    price = _latest_price_expression()
    row = conn.execute(
        f"SELECT COALESCE(SUM(p.quantity * COALESCE({price}, p.cost_basis)), 0.0) "
        "FROM portfolio_positions AS p"
    ).fetchone()
    return float(row[0] or 0.0)


def _cash_value(conn: sqlite3.Connection, as_of: str = "") -> float:
    if as_of:
        row = conn.execute(
            "SELECT COALESCE(SUM(amount), 0.0) FROM transactions WHERE date <= ?", (as_of,)
        ).fetchone()
    else:
        row = conn.execute("SELECT COALESCE(SUM(amount), 0.0) FROM transactions").fetchone()
    return float(row[0] or 0.0)


# -- tool implementations ---------------------------------------------------

def get_net_worth(conn: sqlite3.Connection, args: dict[str, Any]) -> dict[str, float]:
    """Market value of holdings plus net cash from signed transactions."""
    as_of = str(args.get("as_of") or "")
    cash = _cash_value(conn, as_of)
    investments = _investment_value(conn)
    return {
        "net_worth": round(investments + cash, 2),
        "investments": round(investments, 2),
        "cash": round(cash, 2),
    }


def get_net_worth_history(conn: sqlite3.Connection, args: dict[str, Any]) -> list[dict[str, Any]]:
    limit = int(args.get("limit", 100))
    return _rows(
        conn.execute(
            "SELECT date, total_value, breakdown_json FROM net_worth_snapshots "
            "ORDER BY date DESC LIMIT ?",
            (limit,),
        )
    )


def get_transactions(conn: sqlite3.Connection, args: dict[str, Any]) -> list[dict[str, Any]]:
    clauses: list[str] = []
    values: list[Any] = []
    transaction_type = str(args.get("type") or "")
    if transaction_type:
        clauses.append("type = ?")
        values.append(transaction_type)
    start_date = str(args.get("start_date") or "")
    if start_date:
        clauses.append("date >= ?")
        values.append(start_date)
    end_date = str(args.get("end_date") or "")
    if end_date:
        clauses.append("date <= ?")
        values.append(end_date)
    where = f"WHERE {' AND '.join(clauses)} " if clauses else ""
    values.append(int(args.get("limit", 100)))
    return _rows(
        conn.execute(
            "SELECT id, date, amount, type, category, description, account "
            f"FROM transactions {where}ORDER BY date DESC, id DESC LIMIT ?",
            values,
        )
    )


def get_expenses(conn: sqlite3.Connection, args: dict[str, Any]) -> list[dict[str, Any]]:
    clauses = ["type='expense'"]
    values: list[Any] = []
    category = str(args.get("category") or "")
    if category:
        clauses.append("category = ?")
        values.append(category)
    month = str(args.get("month") or "")
    if month:
        clauses.append("date LIKE ?")
        values.append(f"{month}%")
    values.append(int(args.get("limit", 100)))
    return _rows(
        conn.execute(
            "SELECT id, date, ABS(amount) AS amount, category, description, account "
            f"FROM transactions WHERE {' AND '.join(clauses)} "
            "ORDER BY date DESC, id DESC LIMIT ?",
            values,
        )
    )


def get_income(conn: sqlite3.Connection, args: dict[str, Any]) -> list[dict[str, Any]]:
    return get_transactions(conn, {**args, "type": "income"})


def get_spending_by_category(
    conn: sqlite3.Connection, args: dict[str, Any]
) -> list[dict[str, Any]]:
    month = str(args.get("month") or "")
    if month:
        rows = conn.execute(
            "SELECT category, -SUM(amount) AS total FROM transactions "
            "WHERE type='expense' AND date LIKE ? GROUP BY category ORDER BY total DESC",
            (f"{month}%",),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT category, -SUM(amount) AS total FROM transactions "
            "WHERE type='expense' GROUP BY category ORDER BY total DESC"
        ).fetchall()
    return [{"category": row[0], "total": float(row[1] or 0.0)} for row in rows]


def get_portfolio_value(conn: sqlite3.Connection, args: dict[str, Any]) -> dict[str, Any]:
    value = _investment_value(conn)
    count = conn.execute("SELECT COUNT(*) FROM portfolio_positions").fetchone()[0]
    return {"total_value": round(value, 2), "positions": int(count)}


def get_positions(conn: sqlite3.Connection, args: dict[str, Any]) -> list[dict[str, Any]]:
    portfolio_name = str(args.get("portfolio_name") or "default")
    return _rows(
        conn.execute(
            "SELECT symbol, quantity, cost_basis, purchase_date, portfolio_name "
            "FROM portfolio_positions WHERE portfolio_name = ? ORDER BY symbol",
            (portfolio_name,),
        )
    )


def get_watchlist(conn: sqlite3.Connection, args: dict[str, Any]) -> list[dict[str, Any]]:
    name = str(args.get("name") or "default")
    return _rows(
        conn.execute(
            "SELECT symbol, name, added_date FROM watchlists "
            "WHERE name = ? ORDER BY symbol",
            (name,),
        )
    )


def _optional_table_rows(
    conn: sqlite3.Connection, table: str, columns: str, limit: int
) -> list[dict[str, Any]]:
    if not _table_exists(conn, table):
        return []
    return _rows(
        conn.execute(f"SELECT {columns} FROM {table} ORDER BY 1 LIMIT ?", (limit,))
    )


def get_goals(conn: sqlite3.Connection, args: dict[str, Any]) -> list[dict[str, Any]]:
    return _optional_table_rows(conn, "goals", "name, target, current", int(args.get("limit", 100)))


def get_debts(conn: sqlite3.Connection, args: dict[str, Any]) -> list[dict[str, Any]]:
    return _optional_table_rows(conn, "debts", "*", int(args.get("limit", 100)))


def get_wishlists(conn: sqlite3.Connection, args: dict[str, Any]) -> list[dict[str, Any]]:
    return _optional_table_rows(conn, "wishlists", "*", int(args.get("limit", 100)))


# -- registry ---------------------------------------------------------------

_LIMIT = ToolParameter("limit", int, default=100, description="Maximum rows to return")
_MONTH = ToolParameter("month", str, default="", description="Filter by YYYY-MM prefix")

TOOL_REGISTRY: dict[str, ToolSpec] = {
    spec.name: spec
    for spec in (
        ToolSpec(
            name="get_net_worth",
            description="Return investments plus net cash from recorded transactions.",
            parameters=(ToolParameter("as_of", str, default="", description="Upper date bound"),),
            handler=get_net_worth,
        ),
        ToolSpec(
            name="get_net_worth_history",
            description="Return recorded net worth snapshots, newest first.",
            parameters=(_LIMIT,),
            handler=get_net_worth_history,
        ),
        ToolSpec(
            name="get_transactions",
            description="Return signed transactions with optional type and date filters.",
            parameters=(
                ToolParameter("type", str, default="", description="expense or income"),
                ToolParameter("start_date", str, default=""),
                ToolParameter("end_date", str, default=""),
                _LIMIT,
            ),
            handler=get_transactions,
        ),
        ToolSpec(
            name="get_expenses",
            description="Return expenses with positive amounts.",
            parameters=(
                _MONTH,
                ToolParameter("category", str, default=""),
                _LIMIT,
            ),
            handler=get_expenses,
        ),
        ToolSpec(
            name="get_income",
            description="Return recorded income entries.",
            parameters=(_LIMIT,),
            handler=get_income,
        ),
        ToolSpec(
            name="get_spending_by_category",
            description="Return expense totals grouped by category.",
            parameters=(_MONTH,),
            handler=get_spending_by_category,
        ),
        ToolSpec(
            name="get_portfolio_value",
            description="Return the current market value of portfolio positions.",
            parameters=(),
            handler=get_portfolio_value,
        ),
        ToolSpec(
            name="get_positions",
            description="Return holdings for a portfolio.",
            parameters=(ToolParameter("portfolio_name", str, default="default"),),
            handler=get_positions,
        ),
        ToolSpec(
            name="get_watchlist",
            description="Return symbols on a watchlist.",
            parameters=(ToolParameter("name", str, default="default"),),
            handler=get_watchlist,
        ),
        ToolSpec(
            name="get_goals",
            description="Return savings goals; empty until the goals table is initialised.",
            parameters=(_LIMIT,),
            handler=get_goals,
        ),
        ToolSpec(
            name="get_debts",
            description="Return active debts recorded by the debt tracker.",
            parameters=(_LIMIT,),
            handler=get_debts,
        ),
        ToolSpec(
            name="get_wishlists",
            description="Return wishlist items grouped by list name.",
            parameters=(_LIMIT,),
            handler=get_wishlists,
        ),
    )
}


def registered_tool_names() -> list[str]:
    return sorted(TOOL_REGISTRY)
