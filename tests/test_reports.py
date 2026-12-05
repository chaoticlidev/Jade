"""Tests for report generation and formatters."""
from __future__ import annotations

import pytest


# ── ReportGenerator ──────────────────────────────────────────────────────────

def test_portfolio_performance_no_data(conn):
    from jade.reports import ReportGenerator

    gen = ReportGenerator(conn)
    result = gen.portfolio_performance()
    assert result == {}


def test_portfolio_performance_with_data(conn):
    from jade.reports import ReportGenerator

    # Insert some price history
    conn.execute(
        "INSERT INTO price_history (symbol, timestamp, close, volume) "
        "VALUES ('AAPL', '2024-06-01 00:00:00', 150.0, 1000)"
    )
    conn.execute(
        "INSERT INTO price_history (symbol, timestamp, close, volume) "
        "VALUES ('AAPL', '2024-06-02 00:00:00', 155.0, 1200)"
    )
    conn.commit()
    gen = ReportGenerator(conn)
    result = gen.portfolio_performance()
    assert "AAPL" in result
    assert result["AAPL"]["data_points"] == 2
    assert result["AAPL"]["high"] == 155.0
    assert result["AAPL"]["low"] == 150.0


def test_monthly_spending(conn):
    from jade.reports import ReportGenerator

    conn.execute(
        "INSERT INTO transactions (date, amount, type, category) "
        "VALUES ('2024-06-01', -50.0, 'expense', 'Food')"
    )
    conn.execute(
        "INSERT INTO transactions (date, amount, type, category) "
        "VALUES ('2024-06-02', -30.0, 'expense', 'Transport')"
    )
    conn.commit()
    gen = ReportGenerator(conn)
    spending = gen.monthly_spending("2024-06")
    assert len(spending) == 2
    cats = {row[0]: row[1] for row in spending}
    assert cats["Food"] == 50.0
    assert cats["Transport"] == 30.0


def test_monthly_spending_empty(conn):
    from jade.reports import ReportGenerator

    gen = ReportGenerator(conn)
    assert gen.monthly_spending("2099-01") == []


def test_net_worth(conn):
    from jade.reports import ReportGenerator

    conn.execute(
        "INSERT INTO net_worth_snapshots (date, total_value, breakdown_json) "
        "VALUES ('2024-06-01', 10000.0, '{}')"
    )
    conn.commit()
    gen = ReportGenerator(conn)
    snapshots = gen.net_worth()
    assert len(snapshots) == 1
    assert snapshots[0]["total_value"] == 10000.0


def test_tax_summary(conn):
    from jade.reports import ReportGenerator

    conn.execute(
        "INSERT INTO transactions (date, amount, type, category) "
        "VALUES ('2024-06-01', -5000.0, 'expense', 'Medical')"
    )
    conn.execute(
        "INSERT INTO transactions (date, amount, type, category) "
        "VALUES ('2024-06-02', -2000.0, 'expense', 'Charity')"
    )
    conn.commit()
    gen = ReportGenerator(conn)
    tax = gen.tax_summary("2024")
    assert tax["Medical"] == 5000.0
    assert tax["Charity"] == 2000.0


# ── CSV formatter ────────────────────────────────────────────────────────────

def test_to_csv_empty():
    from jade.reports.formatters import to_csv

    assert to_csv([]) == ""


def test_to_csv_basic():
    from jade.reports.formatters import to_csv

    rows = [{"symbol": "AAPL", "price": 150.0}, {"symbol": "GOOGL", "price": 2800.0}]
    result = to_csv(rows)
    assert "symbol" in result
    assert "price" in result
    assert "AAPL" in result
    assert "GOOGL" in result


def test_to_csv_single_row():
    from jade.reports.formatters import to_csv

    rows = [{"name": "Test", "value": 42}]
    result = to_csv(rows)
    assert result.strip().endswith("42")


# ── Markdown formatter ───────────────────────────────────────────────────────

def test_to_markdown_empty():
    from jade.reports.formatters import to_markdown

    result = to_markdown("Test Title", [])
    assert "# Test Title" in result
    assert "_No data._" in result


def test_to_markdown_basic():
    from jade.reports.formatters import to_markdown

    rows = [{"symbol": "AAPL", "price": 150.0}]
    result = to_markdown("Portfolio", rows)
    assert "# Portfolio" in result
    assert "| symbol" in result
    assert "| AAPL" in result


def test_to_markdown_multiple_rows():
    from jade.reports.formatters import to_markdown

    rows = [
        {"symbol": "AAPL", "price": 150.0},
        {"symbol": "GOOGL", "price": 2800.0},
    ]
    result = to_markdown("Holdings", rows)
    assert "AAPL" in result
    assert "GOOGL" in result


# ── HTML formatter ───────────────────────────────────────────────────────────

def test_to_html_basic():
    from jade.reports.formatters import to_html

    rows = [{"symbol": "AAPL", "price": 150.0}]
    result = to_html("Portfolio", rows)
    assert "<!DOCTYPE html>" in result
    assert "<title>Portfolio</title>" in result
    assert "<th>symbol</th>" in result
    assert "<td>AAPL</td>" in result


def test_to_html_xss_escape():
    """The HTML formatter should escape malicious content to prevent XSS."""
    from jade.reports.formatters import to_html

    rows = [
        {"description": "<script>alert(1)</script>", "amount": "100"},
    ]
    result = to_html("Test", rows)
    # The raw script tag should NOT appear in the output
    assert "<script>alert(1)</script>" not in result
    # The escaped version SHOULD appear
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in result


def test_to_html_xss_escape_multiple_fields():
    """All user-derived values should be HTML-escaped, not just 'description'."""
    from jade.reports.formatters import to_html

    rows = [
        {"name": "<b>bold</b>", "url": "http://example.com?q=<script>"},
    ]
    result = to_html("XSS Test", rows)
    assert "<b>bold</b>" not in result
    assert "&lt;b&gt;bold&lt;/b&gt;" in result
    assert "&lt;script&gt;" in result


def test_to_html_empty_rows():
    """to_html with empty rows should return a minimal HTML page."""
    from jade.reports.formatters import to_html

    result = to_html("Empty", [])
    assert "<!DOCTYPE html>" in result
    assert "<title>Empty</title>" in result
    # No table rows since there's no data
    assert "<td>" not in result


def test_to_html_special_characters():
    """HTML formatter should handle ampersands, quotes, and angle brackets."""
    from jade.reports.formatters import to_html

    rows = [{"note": "AT&T says \"hello\" <world>"}]
    result = to_html("Special", rows)
    assert "&amp;" in result
    assert "&quot;" in result
    assert "&lt;" in result
    assert "&gt;" in result


# ── Formatter package exports ────────────────────────────────────────────────

def test_formatters_package_exports():
    from jade.reports import to_csv, to_html, to_markdown
    assert callable(to_csv)
    assert callable(to_html)
    assert callable(to_markdown)
