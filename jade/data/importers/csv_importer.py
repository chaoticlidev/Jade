"""CSV import and export for positions and transactions."""
from __future__ import annotations

import csv
import io
import re
import sqlite3
from pathlib import Path
from typing import Any, Iterator

EXPENSE_COLUMNS = ("date", "amount", "description", "category", "account")
CHUNK_SIZE = 1000

FORMULA_PREFIXES = ("=", "+", "-", "@")


def csv_safe_field(value: Any) -> str:
    """Neutralize spreadsheet formulas without changing the stored value."""
    text = str(value if value is not None else "")
    return "'" + text if text.startswith(FORMULA_PREFIXES) else text


def csv_restore_field(value: Any) -> str:
    """Undo the export-time prefix used to neutralize spreadsheet formulas."""
    text = str(value if value is not None else "")
    if len(text) > 1 and text[0] == "'" and text[1] in FORMULA_PREFIXES:
        return text[1:]
    return text

_HEADER_ALIASES = {
    "date": ("date", "transactiondate", "posteddate", "postingdate"),
    "amount": ("amount", "value"),
    "description": ("description", "desc", "memo", "details", "note"),
    "category": ("category", "cat"),
    "account": ("account", "acct"),
}


class CsvImportError(ValueError):
    """Raised when a CSV cannot be imported without losing or guessing data."""


def _normalize_header(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (value or "").lower())


def _chunks(
    rows: Iterator[dict[str, Any]], size: int = CHUNK_SIZE
) -> Iterator[list[dict[str, Any]]]:
    """Yield bounded batches so large files do not need to fit in memory."""
    batch: list[dict[str, Any]] = []
    for row in rows:
        batch.append(row)
        if len(batch) >= size:
            yield batch
            batch = []
    if batch:
        yield batch


def _open_reader(path: str) -> tuple[Any, Any, dict[str, str]]:
    try:
        handle = open(path, "r", encoding="utf-8", newline="")
    except OSError as exc:
        raise CsvImportError(f"Unable to read CSV file: {exc}") from exc
    reader = csv.DictReader(handle)
    original_headers = list(reader.fieldnames or [])
    return reader, handle, {name: _normalize_header(name) for name in original_headers}


def _column(normalized: dict[str, str], aliases: tuple[str, ...]) -> str | None:
    for original, norm in normalized.items():
        if norm in aliases:
            return original
    return None


def _begin(conn: sqlite3.Connection, savepoint: str) -> None:
    conn.execute(f"SAVEPOINT {savepoint}")


def _rollback(conn: sqlite3.Connection, savepoint: str) -> None:
    conn.execute(f"ROLLBACK TO SAVEPOINT {savepoint}")
    conn.execute(f"RELEASE SAVEPOINT {savepoint}")


def _import_holdings(conn: sqlite3.Connection, path: str, portfolio_name: str) -> int:
    reader, handle, normalized = _open_reader(path)
    mappings = {
        "symbol": _column(normalized, ("symbol", "ticker")),
        "quantity": _column(normalized, ("quantity", "shares")),
        "cost_basis": _column(normalized, ("costbasis",)),
        "purchase_date": _column(normalized, ("purchasedate",)),
    }
    missing = [field for field in ("symbol", "quantity") if mappings[field] is None]
    if missing:
        handle.close()
        raise CsvImportError(f"Missing required column(s): {', '.join(missing)}")

    savepoint = "jade_holdings_import"
    count = 0
    _begin(conn, savepoint)
    try:
        for batch in _chunks(reader):
            records: list[tuple[str, float, float, str | None, str]] = []
            for row in batch:
                symbol = str(row.get(mappings["symbol"]) or "").strip()
                if not symbol:
                    continue
                try:
                    quantity = float(row.get(mappings["quantity"]) or 0)
                    cost = float(row.get(mappings["cost_basis"]) or 0)
                except (TypeError, ValueError) as exc:
                    raise CsvImportError(f"Invalid numeric value in row: {row}") from exc
                date = row.get(mappings["purchase_date"]) or None
                records.append((symbol, quantity, cost, date, portfolio_name))
            if records:
                conn.executemany(
                    """INSERT INTO portfolio_positions
                       (symbol, quantity, cost_basis, purchase_date, portfolio_name)
                       VALUES (?, ?, ?, ?, ?)
                       ON CONFLICT(symbol, portfolio_name)
                       DO UPDATE SET quantity=excluded.quantity, cost_basis=excluded.cost_basis""",
                    records,
                )
                count += len(records)
        conn.execute(f"RELEASE SAVEPOINT {savepoint}")
        conn.commit()
    except Exception:
        _rollback(conn, savepoint)
        raise
    finally:
        handle.close()
    return count


def _is_duplicate(conn: sqlite3.Connection, key: tuple) -> bool:
    row = conn.execute(
        "SELECT 1 FROM transactions WHERE type='expense' AND date=? "
        "AND ABS(amount)=? AND COALESCE(description, '')=? "
        "AND COALESCE(category, '')=? AND COALESCE(account, '')=? LIMIT 1",
        key,
    ).fetchone()
    return row is not None


def _import_expenses(conn: sqlite3.Connection, path: str) -> int:
    reader, handle, normalized = _open_reader(path)
    mappings = {
        field: _column(normalized, aliases)
        for field, aliases in _HEADER_ALIASES.items()
        if field != "type"
    }
    missing = [field for field in ("date", "amount") if mappings[field] is None]
    if missing:
        handle.close()
        raise CsvImportError(f"Missing required column(s): {', '.join(missing)}")

    savepoint = "jade_expenses_import"
    count = 0
    seen: set[tuple] = set()
    _begin(conn, savepoint)
    try:
        for batch in _chunks(reader):
            records: list[tuple[str, float, str, str, str]] = []
            for row in batch:
                raw_date = str(row.get(mappings["date"]) or "").strip()
                raw_amount = str(row.get(mappings["amount"]) or "").strip()
                if not raw_date or not raw_amount:
                    raise CsvImportError("Rows must contain both date and amount.")
                try:
                    amount = float(raw_amount)
                except ValueError as exc:
                    raise CsvImportError(f"Invalid amount: {raw_amount!r}") from exc
                record = (
                    raw_date,
                    -abs(amount),
                    str(row.get(mappings["description"]) or "").strip(),
                    str(row.get(mappings["category"]) or "").strip() or "Uncategorized",
                    str(row.get(mappings["account"]) or "").strip(),
                )
                key = (record[0], abs(record[1]), record[2], record[3], record[4])
                if key in seen or _is_duplicate(conn, key):
                    continue
                seen.add(key)
                records.append(record)
            if records:
                conn.executemany(
                    "INSERT INTO transactions (date, amount, type, category, description, account) "
                    "VALUES (?, ?, 'expense', ?, ?, ?)",
                    [
                        (date, amount, category, description, account)
                        for date, amount, description, category, account in records
                    ],
                )
                count += len(records)
        conn.execute(f"RELEASE SAVEPOINT {savepoint}")
        conn.commit()
    except Exception:
        _rollback(conn, savepoint)
        raise
    finally:
        handle.close()
    return count


def import_holdings_csv(
    conn: sqlite3.Connection, csv_file: str, portfolio_name: str = "default"
) -> int:
    """Import positions, updating existing symbols with the same portfolio name."""
    return _import_holdings(conn, csv_file, portfolio_name)


def import_expenses_csv(conn: sqlite3.Connection, csv_file: str) -> int:
    """Import expenses atomically, auto-detecting columns and skipping duplicates."""
    return _import_expenses(conn, csv_file)


def import_wishlist_csv(conn: sqlite3.Connection, csv_file: str, list_name: str) -> int:
    """Import wishlist items in bounded batches."""
    reader, handle, normalized = _open_reader(csv_file)
    item_column = _column(normalized, ("item", "name", "description"))
    if item_column is None:
        handle.close()
        raise CsvImportError("Missing required column(s): item")
    price_column = _column(normalized, ("price", "amount"))

    savepoint = "jade_wishlist_import"
    count = 0
    _begin(conn, savepoint)
    try:
        for batch in _chunks(reader):
            records: list[tuple[str, str, float]] = []
            for row in batch:
                item = csv_restore_field(row.get(item_column) or "").strip()
                if not item:
                    continue
                price = 0.0
                if price_column and row.get(price_column):
                    try:
                        price = abs(float(row[price_column]))
                    except (TypeError, ValueError) as exc:
                        raise CsvImportError(f"Invalid price: {row[price_column]!r}") from exc
                records.append((list_name, item, price))
            if records:
                before = conn.total_changes
                conn.executemany(
                    "INSERT OR IGNORE INTO wishlists (list_name, item, price) VALUES (?, ?, ?)",
                    records,
                )
                count += conn.total_changes - before
        conn.execute(f"RELEASE SAVEPOINT {savepoint}")
        conn.commit()
    except Exception:
        _rollback(conn, savepoint)
        raise
    finally:
        handle.close()
    return count


def export_expenses_csv(conn: sqlite3.Connection, path: str | None = None) -> str:
    """Export expenses in the exact shape ``import_expenses_csv`` consumes."""
    rows = conn.execute(
        "SELECT date, ABS(amount) AS amount, COALESCE(description, ''), "
        "COALESCE(category, ''), COALESCE(account, '') FROM transactions "
        "WHERE type='expense' ORDER BY id"
    ).fetchall()
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=list(EXPENSE_COLUMNS), lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow(
            {
                key: csv_safe_field(value)
                for key, value in zip(EXPENSE_COLUMNS, row)
            }
        )
    text = buffer.getvalue()
    if path:
        Path(path).write_text(text, encoding="utf-8", newline="")
    return text
