"""Phase 6 CLI acceptance checks."""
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


def test_help_lists_every_command():
    import contextlib
    import io

    import pytest

    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer), pytest.raises(SystemExit):
        main(["--help"])
    output = buffer.getvalue()
    for command in (
        "briefing", "weekly", "options", "chart", "add", "remove", "list",
        "watch", "unwatch", "import", "export", "debt", "metrics", "convert",
        "wishlist", "alert", "config", "ai", "ask", "tui", "web", "ml",
        "train-anomaly",
    ):
        assert command in output


def test_ai_setup_stores_key_without_network(tmp_path, monkeypatch, capsys):
    _config_for(tmp_path, monkeypatch)
    monkeypatch.setenv("JADE_KEYSTORE_PASSPHRASE", "test-master-passphrase")
    with patch("keyring.set_password", side_effect=RuntimeError("no keyring")):
        result = main(["ai", "setup", "--provider", "openai", "--key", "test-key-123"])
    assert result == 0
    output = capsys.readouterr().out
    assert "OPENAI_API_KEY" in output
    assert "test-key-123" not in output
    assert (tmp_path / "keys.enc").exists()


def test_ai_setup_rejects_unknown_provider(tmp_path, monkeypatch, capsys):
    _config_for(tmp_path, monkeypatch)
    assert main(["ai", "setup", "--provider", "unknown", "--key", "x"]) == 2
    assert "Unknown provider" in capsys.readouterr().err


def test_ai_status_without_providers(tmp_path, monkeypatch, capsys):
    _config_for(tmp_path, monkeypatch)
    with patch("jade.cli.build_model_chain") as chain:
        chain.return_value.providers = []
        assert main(["ai", "status"]) == 0
    assert "no data" in capsys.readouterr().out


def test_ml_retrain_volume_anomaly_help():
    import contextlib
    import io

    import pytest

    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer), pytest.raises(SystemExit):
        main(["ml", "--help"])
    assert "retrain" in buffer.getvalue()
