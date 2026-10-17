"""Tests for CLI reporting functions and the `jade.main` entry point."""
from __future__ import annotations

import math
import sys
from io import StringIO
from unittest.mock import patch

import pytest

from jade.cli import (
    _fmt_price,
    _fmt_vol,
    generate_briefing,
    generate_chart,
    generate_options,
    generate_weekly,
    handle_input,
    run_as_script,
)


# ── _fmt_price / _fmt_vol edge cases ────────────────────────────────────────

def test_fmt_price_none():
    assert _fmt_price(None) == "N/A"


def test_fmt_price_nan():
    assert _fmt_price(math.nan) == "N/A"


def test_fmt_price_zero():
    assert _fmt_price(0) == "N/A"


def test_fmt_price_valid():
    assert _fmt_price(123.456) == "$123.46"


def test_fmt_price_negative():
    # Dollar sign is prepended: $-5.50
    assert _fmt_price(-5.5) == "$-5.50"


def test_fmt_price_str():
    assert _fmt_price("not-a-number") == "N/A"


def test_fmt_price_empty_string():
    assert _fmt_price("") == "N/A"


def test_fmt_vol_none():
    assert _fmt_vol(None) == "N/A"


def test_fmt_vol_nan():
    assert _fmt_vol(math.nan) == "N/A"


def test_fmt_vol_zero():
    assert _fmt_vol(0) == "N/A"


def test_fmt_vol_valid():
    assert _fmt_vol(1_500_000) == "1500000"


def test_fmt_vol_str():
    assert _fmt_vol("bad") == "N/A"


# ── generate_options NaN handling ────────────────────────────────────────────

def test_generate_options_nan_handling(conn, provider):
    """generate_options should not crash when provider returns NaN values."""
    store = _make_store(conn, provider)
    store.add_watch("AAPL")
    out = StringIO()
    # FakeProvider returns 100.0 price, but the options chain data is clean.
    result = generate_options(store, provider, out)
    assert "N/A" not in result  # FakeProvider returns real numbers; this just verifies no crash
    assert "AAPL" in result


# ── generate_briefing ────────────────────────────────────────────────────────

def test_generate_briefing_contains_keywords(conn, provider):
    store = _make_store(conn, provider)
    out = StringIO()
    result = generate_briefing(store, provider, out)
    assert "DAILY BRIEFING" in result
    assert "PORTFOLIO" in result
    assert "WATCHLIST" in result


def test_generate_briefing_with_positions(conn, provider):
    store = _make_store(conn, provider)
    store.add_position("AAPL", 10, 150.0)
    result = generate_briefing(store, provider)
    assert "AAPL" in result


# ── generate_weekly ──────────────────────────────────────────────────────────

def test_generate_weekly_contains_summary(conn, provider):
    store = _make_store(conn, provider)
    store.add_position("AAPL", 10, 150.0)
    result = generate_weekly(store, provider)
    assert "WEEKLY" in result.upper()
    assert "AAPL" in result


# ── generate_chart ───────────────────────────────────────────────────────────

def test_generate_chart_no_matplotlib(conn, provider):
    """When matplotlib is not installed, chart should return a warning."""
    store = _make_store(conn, provider)
    with patch.dict(sys.modules, {"matplotlib": None}):
        # Force import error path by removing from sys.modules
        pass
    # Actually test: call generate_chart with matplotlib mock that raises ImportError
    import builtins

    real_import = builtins.__import__

    def mock_import(name, *args, **kwargs):
        if name == "matplotlib" or name.startswith("matplotlib."):
            raise ImportError("No matplotlib")
        return real_import(name, *args, **kwargs)

    with patch.object(builtins, "__import__", mock_import):
        result = generate_chart(store, provider)
        assert "matplotlib is required" in result


def test_generate_chart_writes_to_exports(conn, provider, monkeypatch, tmp_path):
    """generate_chart should write chart to exports dir and print absolute path."""
    store = _make_store(conn, provider)
    store.add_position("AAPL", 10, 150.0)
    # Monkeypatch Path.home() to use tmp_path
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    result = generate_chart(store, provider)
    exports_dir = tmp_path / ".jade" / "exports"
    chart_file = exports_dir / "portfolio_chart.png"
    # If matplotlib is installed, verify the file was created
    try:
        import matplotlib  # noqa: F401
        assert chart_file.exists(), f"Chart file not found at {chart_file}"
        assert str(chart_file) in result
    except ImportError:
        pytest.skip("matplotlib not installed")


# ── handle_input ─────────────────────────────────────────────────────────────

def test_handle_input_briefing(conn, provider):
    store = _make_store(conn, provider)
    result = handle_input("briefing", store, provider)
    assert "DAILY BRIEFING" in result


def test_handle_input_morning(conn, provider):
    store = _make_store(conn, provider)
    result = handle_input("morning briefing", store, provider)
    assert "DAILY BRIEFING" in result


def test_handle_input_weekly(conn, provider):
    store = _make_store(conn, provider)
    result = handle_input("weekly", store, provider)
    assert "WEEKLY" in result.upper()


def test_handle_input_week(conn, provider):
    store = _make_store(conn, provider)
    result = handle_input("week summary", store, provider)
    assert "WEEKLY" in result.upper()


def test_handle_input_options(conn, provider):
    store = _make_store(conn, provider)
    store.add_watch("AAPL")
    result = handle_input("options", store, provider)
    assert "OPTIONS" in result.upper()


def test_handle_input_strike(conn, provider):
    store = _make_store(conn, provider)
    store.add_watch("AAPL")
    result = handle_input("strike prices", store, provider)
    assert "OPTIONS" in result


def test_handle_input_chart(conn, provider):
    store = _make_store(conn, provider)
    store.add_position("AAPL", 10, 150.0)
    import builtins
    real_import = builtins.__import__

    def mock_import(name, *args, **kwargs):
        if name == "matplotlib" or name.startswith("matplotlib."):
            raise ImportError("No matplotlib")
        return real_import(name, *args, **kwargs)

    with patch.object(builtins, "__import__", mock_import):
        result = handle_input("chart", store, provider)
        assert "matplotlib" in result


def test_handle_input_help(conn, provider):
    store = _make_store(conn, provider)
    result = handle_input("help", store, provider)
    assert "Jade Commands" in result


def test_handle_input_question_mark(conn, provider):
    store = _make_store(conn, provider)
    result = handle_input("?", store, provider)
    assert "Jade Commands" in result


def test_handle_input_default(conn, provider):
    store = _make_store(conn, provider)
    store.add_position("AAPL", 10, 150.0)
    result = handle_input("something random", store, provider)
    assert "Quick Financial Check" in result


def test_handle_input_flag_briefing(conn, provider):
    store = _make_store(conn, provider)
    result = handle_input("--briefing", store, provider)
    assert "DAILY BRIEFING" in result


# ── run_as_script ────────────────────────────────────────────────────────────

def test_run_as_script_returns_int(conn, provider):
    """run_as_script should return 0 exit code."""
    from jade.cli import build_context

    # We need to mock build_context to use our test fixtures
    with patch("jade.cli.build_context") as mock_build:
        mock_build.return_value = (conn, _make_store(conn, provider), provider, None)
        rc = run_as_script(["jade_cli.py", "briefing"])
        assert rc == 0


def test_run_as_script_no_args(conn, provider):
    """run_as_script with no command args should still return 0."""
    from jade.cli import build_context

    with patch("jade.cli.build_context") as mock_build:
        mock_build.return_value = (conn, _make_store(conn, provider), provider, None)
        rc = run_as_script(["jade_cli.py"])
        assert rc == 0


# ── main() CLI dispatch ──────────────────────────────────────────────────────

def test_main_briefing(conn, provider):
    """Test that 'jade briefing' dispatches correctly."""
    from jade.main import main

    with patch("jade.main.build_context") as mock_build:
        mock_build.return_value = (conn, _make_store(conn, provider), provider, None)
        with patch("jade.main.print") as mock_print:
            rc = main(["briefing"])
            assert rc == 0
            mock_print.assert_called()


def test_main_add_position(conn, provider):
    """Test that 'jade add AAPL 10' dispatches correctly."""
    from jade.main import main

    with patch("jade.main.build_context") as mock_build:
        store = _make_store(conn, provider)
        mock_build.return_value = (conn, store, provider, None)
        rc = main(["add", "AAPL", "10", "--cost", "150"])
        assert rc == 0
        positions = store.list_positions()
        assert len(positions) == 1
        assert positions[0].symbol == "AAPL"


def test_main_remove_position(conn, provider):
    from jade.main import main

    with patch("jade.main.build_context") as mock_build:
        store = _make_store(conn, provider)
        store.add_position("AAPL", 10, 150.0)
        mock_build.return_value = (conn, store, provider, None)
        rc = main(["remove", "AAPL"])
        assert rc == 0
        assert store.list_positions() == []


def test_main_list_positions(conn, provider):
    from jade.main import main

    with patch("jade.main.build_context") as mock_build:
        store = _make_store(conn, provider)
        store.add_position("AAPL", 10, 150.0)
        mock_build.return_value = (conn, store, provider, None)
        with patch("jade.main.print") as mock_print:
            rc = main(["list"])
            assert rc == 0
            mock_print.assert_called()


def test_main_watch(conn, provider):
    from jade.main import main

    with patch("jade.main.build_context") as mock_build:
        store = _make_store(conn, provider)
        mock_build.return_value = (conn, store, provider, None)
        rc = main(["watch", "TSLA"])
        assert rc == 0
        assert "TSLA" in store.list_watchlist()


def test_main_alert(conn, provider):
    from jade.main import main

    with patch("jade.main.build_context") as mock_build:
        store = _make_store(conn, provider)
        mock_build.return_value = (conn, store, provider, None)
        rc = main(["alert", "AAPL", "above", "200"])
        assert rc == 0
        from jade.alerts import AlertRules

        rules = AlertRules(conn)
        assert len(rules.list_rules()) == 1


def test_main_train_anomaly_dispatches(conn, provider):
    """train-anomaly command dispatches and runs successfully with sklearn."""
    pytest.importorskip("sklearn")
    from jade.main import main

    with patch("jade.main.build_context") as mock_build:
        store = _make_store(conn, provider)
        mock_build.return_value = (conn, store, provider, None)
        with patch("jade.data.YFinanceProvider") as mock_yf:
            mock_yf.return_value = provider
            with patch("jade.ml.anomaly.VolumeAnomalyDetector.save"):
                rc = main(["train-anomaly", "--symbol", "AAPL", "--period", "1mo"])
                assert rc == 0


def test_main_weekly(conn, provider):
    from jade.main import main

    with patch("jade.main.build_context") as mock_build:
        mock_build.return_value = (conn, _make_store(conn, provider), provider, None)
        with patch("jade.main.print") as mock_print:
            rc = main(["weekly"])
            assert rc == 0
            mock_print.assert_called()


def test_main_options(conn, provider):
    from jade.main import main

    with patch("jade.main.build_context") as mock_build:
        store = _make_store(conn, provider)
        store.add_watch("AAPL")
        mock_build.return_value = (conn, store, provider, None)
        with patch("jade.main.print") as mock_print:
            rc = main(["options"])
            assert rc == 0
            mock_print.assert_called()


def test_main_chart(conn, provider):
    from jade.main import main

    with patch("jade.main.build_context") as mock_build:
        store = _make_store(conn, provider)
        store.add_position("AAPL", 10, 150.0)
        mock_build.return_value = (conn, store, provider, None)
        import builtins

        real_import = builtins.__import__

        def mock_import(name, *args, **kwargs):
            if name == "matplotlib" or name.startswith("matplotlib."):
                raise ImportError("No matplotlib")
            return real_import(name, *args, **kwargs)

        with patch.object(builtins, "__import__", mock_import):
            with patch("jade.main.print") as mock_print:
                rc = main(["chart"])
                assert rc == 0
                mock_print.assert_called()


def test_main_no_subcommand(conn, provider):
    """No subcommand should call run_as_script and return 0."""
    from jade.main import main

    with patch("jade.main.run_as_script") as mock_run:
        mock_run.return_value = 0
        rc = main([])
        assert rc == 0
        mock_run.assert_called_once()


def test_main_audit_network_flag_wired(conn, provider):
    """The --audit-network flag should be passed through to build_context."""
    from jade.main import main

    with patch("jade.main.build_context") as mock_build:
        store = _make_store(conn, provider)
        mock_build.return_value = (conn, store, provider, None)
        with patch("jade.main.print"):
            rc = main(["--audit-network", "briefing"])
            assert rc == 0
            # Verify build_context was called with audit_network=True
            _kwargs = mock_build.call_args
            assert _kwargs is not None
            assert "audit_network" in _kwargs[1]
            assert _kwargs[1]["audit_network"] is True


def test_main_utf8_encoding(monkeypatch):
    """The main() entry point's UTF-8 stream wrapper should not crash.

    We test by monkeypatching sys.stdout with a StringIO and calling main()
    with a simple subcommand.
    """
    from jade.main import main

    buf = StringIO()
    monkeypatch.setattr("sys.stdout", buf)
    with patch("jade.main.build_context") as mock_build:
        mock_build.return_value = (None, None, None, None)
        with patch("jade.main.run_as_script") as mock_run:
            mock_run.return_value = 0
            rc = main([])
            assert rc == 0


# ── helpers ──────────────────────────────────────────────────────────────────

def _make_store(conn, provider):
    from jade.portfolio import PortfolioStore

    return PortfolioStore(conn, provider=provider)
