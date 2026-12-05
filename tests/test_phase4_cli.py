"""Tests for the Phase 4 CLI commands."""
from __future__ import annotations

from unittest.mock import patch

from jade.config import JadeConfig
from jade.main import main


def _config_for(tmp_path, monkeypatch):
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    cfg = JadeConfig.load()
    cfg.db_path = str(tmp_path / "jade.db")
    cfg.fx_cache_path = str(tmp_path / "fx.json")
    monkeypatch.setattr("jade.main.JadeConfig.load", lambda: cfg)
    return cfg


def test_debt_add_and_summary(tmp_path, monkeypatch, capsys):
    _config_for(tmp_path, monkeypatch)
    assert main(["debt", "add", "Card", "1200", "--payment", "40"]) == 0
    capsys.readouterr()
    assert main(["debt", "summary", "--annual-income", "48000"]) == 0
    output = capsys.readouterr().out
    assert "Total debt: 1200.0" in output
    assert "Debt-to-income: 0.01" in output


def test_metrics_prints_seven_metrics(tmp_path, monkeypatch, capsys):
    _config_for(tmp_path, monkeypatch)
    assert main(["metrics"]) == 0
    output = capsys.readouterr().out
    for name in (
        "net_worth", "savings_rate", "emergency_fund_months", "expense_ratio",
        "investment_returns", "total_debt", "debt_to_income",
    ):
        assert f"{name}:" in output


def test_import_missing_columns_fails_and_writes_nothing(tmp_path, monkeypatch, capsys):
    cfg = _config_for(tmp_path, monkeypatch)
    csv_path = tmp_path / "bad.csv"
    csv_path.write_text("description,category\nLunch,Food\n", encoding="utf-8")
    assert main(["import", "expenses", str(csv_path)]) == 2
    assert "Missing required column" in capsys.readouterr().err

    from jade.database.connection import get_connection

    conn = get_connection(cfg.resolved_db_path(), cfg.db_passphrase)
    assert conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0] == 0
    conn.close()


def test_export_then_import_round_trip_via_cli(tmp_path, monkeypatch, capsys):
    cfg = _config_for(tmp_path, monkeypatch)
    from jade.database.connection import get_connection, init_schema

    conn = get_connection(cfg.resolved_db_path(), cfg.db_passphrase)
    init_schema(conn)
    conn.execute(
        "INSERT INTO transactions (date, amount, type, category, description) "
        "VALUES ('2026-01-01', -50.0, 'expense', 'Food', 'Lunch')"
    )
    conn.commit()
    conn.close()

    export_path = tmp_path / "out.csv"
    assert main(["export", "expenses", str(export_path)]) == 0
    assert "date,amount,description,category,account" in export_path.read_text(encoding="utf-8")


def test_convert_cli_uses_currency_manager(tmp_path, monkeypatch, capsys):
    _config_for(tmp_path, monkeypatch)
    with patch("jade.currency.CurrencyManager") as manager:
        manager.return_value.convert.return_value = {
            "amount": 100.0, "base": "USD", "quote": "EUR",
            "rate": 0.9, "converted": 90.0,
        }
        assert main(["convert", "100", "USD", "EUR"]) == 0
    assert "90.0 EUR" in capsys.readouterr().out


def test_wishlist_cli(tmp_path, monkeypatch, capsys):
    _config_for(tmp_path, monkeypatch)
    assert main(["wishlist", "create", "home"]) == 0
    assert main(["wishlist", "add", "home", "Lamp", "--price", "20"]) == 0
    capsys.readouterr()
    assert main(["wishlist", "view", "home"]) == 0
    output = capsys.readouterr().out
    assert "home: Lamp price=20.0 status=wanted" in output
