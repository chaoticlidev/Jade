"""Generic CSV importer for portfolio positions (ported from Notion importer)."""
from __future__ import annotations

import csv
import sqlite3


def import_holdings_csv(conn: sqlite3.Connection, csv_file: str, portfolio_name: str = "default") -> int:
    """Import positions from a CSV with columns: Ticker,Shares,Cost Basis,Purchase Date.

    Returns the number of rows imported.
    """
    count = 0
    with open(csv_file, "r", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            ticker = row.get("Ticker") or row.get("symbol")
            if not ticker:
                continue
            shares = float(row.get("Shares") or row.get("quantity") or 0)
            cost = float(row.get("Cost Basis") or row.get("cost_basis") or 0)
            date = row.get("Purchase Date") or row.get("purchase_date")
            conn.execute(
                """INSERT INTO portfolio_positions
                   (symbol, quantity, cost_basis, purchase_date, portfolio_name)
                   VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(symbol, portfolio_name)
                   DO UPDATE SET quantity=excluded.quantity, cost_basis=excluded.cost_basis""",
                (ticker, shares, cost, date, portfolio_name),
            )
            count += 1
    conn.commit()
    return count


def import_expenses_csv(conn: sqlite3.Connection, csv_file: str) -> int:
    """Import expenses from a CSV with columns: Date,Amount,Category,Description,Account."""
    count = 0
    with open(csv_file, "r", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            date = row.get("Date") or row.get("date")
            amount = float(row.get("Amount") or row.get("amount") or 0)
            category = row.get("Category") or row.get("category") or "Uncategorized"
            desc = row.get("Description") or row.get("description") or ""
            account = row.get("Account") or row.get("account") or ""
            conn.execute(
                "INSERT INTO expenses (date, amount, category, description, account) "
                "VALUES (?, ?, ?, ?, ?)",
                (date, amount, category, desc, account),
            )
            count += 1
    conn.commit()
    return count
