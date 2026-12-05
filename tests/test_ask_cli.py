"""Tests for the `jade ask` command."""
from __future__ import annotations

from unittest.mock import patch

from jade.config import JadeConfig
from jade.main import main


def _config_for(tmp_path, monkeypatch):
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    cfg = JadeConfig.load()
    cfg.db_path = str(tmp_path / "jade.db")
    cfg.keystore_path = str(tmp_path / "keys.enc")
    monkeypatch.setattr("jade.main.JadeConfig.load", lambda: cfg)
    return cfg


def _seed(cfg):
    from jade.database.connection import get_connection, init_schema

    conn = get_connection(cfg.resolved_db_path(), cfg.db_passphrase)
    init_schema(conn)
    conn.execute(
        "INSERT INTO transactions (date, amount, type, category) "
        "VALUES ('2026-01-01', 1000.0, 'income', 'Salary')"
    )
    conn.execute(
        "INSERT INTO transactions (date, amount, type, category) "
        "VALUES ('2026-01-02', -50.0, 'expense', 'Food')"
    )
    conn.commit()
    conn.close()


def test_one_shot_answer_includes_disclaimer(tmp_path, monkeypatch, capsys):
    cfg = _config_for(tmp_path, monkeypatch)
    _seed(cfg)
    with patch("jade.cli.build_model_chain", return_value=None):
        assert main(["ask", "what is my net worth?"]) == 0
    output = capsys.readouterr().out
    assert "950.0" in output
    assert "Verify it before making financial decisions" in output


def test_destructive_question_is_blocked(tmp_path, monkeypatch, capsys):
    _config_for(tmp_path, monkeypatch)
    with patch("jade.cli.build_model_chain", return_value=None):
        assert main(["ask", "delete my transactions"]) == 0
    assert "Blocked" in capsys.readouterr().out


def test_interactive_mode_exits_cleanly(tmp_path, monkeypatch, capsys):
    cfg = _config_for(tmp_path, monkeypatch)
    _seed(cfg)
    with patch("jade.cli.build_model_chain", return_value=None), \
         patch("builtins.input", side_effect=["what is my net worth?", "exit"]):
        assert main(["ask"]) == 0
    assert "950.0" in capsys.readouterr().out
