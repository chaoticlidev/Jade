"""Tests for CSV importers."""
from __future__ import annotations


def test_import_holdings_csv(conn, tmp_path):
    from jade.data.importers.csv_importer import import_holdings_csv

    csv_file = tmp_path / "holdings.csv"
    csv_file.write_text(
        "Ticker,Shares,Cost Basis,Purchase Date\n"
        "AAPL,10,150.00,2024-01-15\n"
        "GOOGL,5,2000.00,2024-02-01\n",
        encoding="utf-8",
    )
    count = import_holdings_csv(conn, str(csv_file))
    assert count == 2
    cur = conn.execute("SELECT symbol, quantity FROM portfolio_positions")
    rows = cur.fetchall()
    assert len(rows) == 2
    assert rows[0]["symbol"] == "AAPL"
    assert rows[0]["quantity"] == 10
    assert rows[1]["symbol"] == "GOOGL"


def test_import_holdings_csv_upsert(conn, tmp_path):
    """Importing the same symbol twice should upsert (update quantity)."""
    from jade.data.importers.csv_importer import import_holdings_csv

    csv_file = tmp_path / "holdings.csv"
    csv_file.write_text(
        "Ticker,Shares,Cost Basis,Purchase Date\n"
        "AAPL,10,150.00,2024-01-15\n",
        encoding="utf-8",
    )
    import_holdings_csv(conn, str(csv_file))

    # Import again with different quantity
    csv_file2 = tmp_path / "holdings2.csv"
    csv_file2.write_text(
        "Ticker,Shares,Cost Basis,Purchase Date\n"
        "AAPL,20,160.00,2024-01-15\n",
        encoding="utf-8",
    )
    count = import_holdings_csv(conn, str(csv_file2))
    assert count == 1
    cur = conn.execute("SELECT symbol, quantity, cost_basis FROM portfolio_positions")
    rows = cur.fetchall()
    assert len(rows) == 1
    assert rows[0]["quantity"] == 20
    assert rows[0]["cost_basis"] == 160.0


def test_import_holdings_csv_alt_headers(conn, tmp_path):
    """Should handle alternative column headers like 'symbol' and 'quantity'."""
    from jade.data.importers.csv_importer import import_holdings_csv

    csv_file = tmp_path / "alt_holdings.csv"
    csv_file.write_text(
        "symbol,quantity,cost_basis,purchase_date\n"
        "AAPL,10,150.00,2024-01-15\n",
        encoding="utf-8",
    )
    count = import_holdings_csv(conn, str(csv_file))
    assert count == 1


def test_import_expenses_csv(conn, tmp_path):
    from jade.data.importers.csv_importer import import_expenses_csv

    csv_file = tmp_path / "expenses.csv"
    csv_file.write_text(
        "Date,Amount,Category,Description,Account\n"
        "2024-06-01,50.00,Food,Pizza dinner,Checking\n"
        "2024-06-02,30.00,Transport,Uber ride,Credit\n",
        encoding="utf-8",
    )
    count = import_expenses_csv(conn, str(csv_file))
    assert count == 2
    cur = conn.execute("SELECT date, amount, type, category FROM transactions")
    rows = cur.fetchall()
    assert len(rows) == 2
    assert rows[0]["date"] == "2024-06-01"
    assert rows[0]["amount"] == -50.0
    assert rows[0]["type"] == "expense"
    assert rows[0]["category"] == "Food"


def test_import_expenses_csv_alt_headers(conn, tmp_path):
    """Should handle lowercase column headers."""
    from jade.data.importers.csv_importer import import_expenses_csv

    csv_file = tmp_path / "alt_expenses.csv"
    csv_file.write_text(
        "date,amount,category,description,account\n"
        "2024-06-01,50.00,Food,Pizza,Checking\n",
        encoding="utf-8",
    )
    count = import_expenses_csv(conn, str(csv_file))
    assert count == 1


def test_import_expenses_csv_minimal_columns(conn, tmp_path):
    """Should import with minimal required columns (Date, Amount)."""
    from jade.data.importers.csv_importer import import_expenses_csv

    csv_file = tmp_path / "minimal_expenses.csv"
    csv_file.write_text(
        "Date,Amount\n"
        "2024-06-01,100.00\n",
        encoding="utf-8",
    )
    count = import_expenses_csv(conn, str(csv_file))
    assert count == 1


def test_import_holdings_csv_skip_empty_ticker(conn, tmp_path):
    """Rows with missing ticker should be skipped."""
    from jade.data.importers.csv_importer import import_holdings_csv

    csv_file = tmp_path / "partial.csv"
    csv_file.write_text(
        "Ticker,Shares,Cost Basis\n"
        ",10,100.00\n"
        "AAPL,20,200.00\n",
        encoding="utf-8",
    )
    count = import_holdings_csv(conn, str(csv_file))
    assert count == 1  # Only AAPL counted
