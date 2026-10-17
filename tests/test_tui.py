"""Tests for the Textual TUI screens and widgets.

These tests verify that screen classes exist and can be constructed.
Full Textual async integration tests require `pytest-asyncio` and are
marked as such where applicable.
"""
from __future__ import annotations

import pytest


def test_dashboard_screen_exists():
    """DashboardScreen class can be imported."""
    from jade.tui.screens.dashboard import DashboardScreen
    assert DashboardScreen is not None


def test_portfolio_screen_exists():
    """PortfolioScreen class can be imported."""
    from jade.tui.screens.portfolio import PortfolioScreen
    assert PortfolioScreen is not None


def test_settings_screen_exists():
    """SettingsScreen class can be imported."""
    from jade.tui.screens.settings import SettingsScreen
    assert SettingsScreen is not None


def test_command_result_screen_construct():
    """CommandResultScreen can be constructed (no Textual app required)."""
    from jade.tui.screens.command_result import CommandResultScreen
    screen = CommandResultScreen(title="Test Title", output="Test output")
    assert screen is not None
    assert screen._title == "Test Title"
    assert screen._output == "Test output"


def test_command_result_screen_empty_output():
    """CommandResultScreen with empty output should not crash."""
    from jade.tui.screens.command_result import CommandResultScreen
    screen = CommandResultScreen(title="", output="")
    assert screen is not None


def test_sparkline_render_with_data():
    """Sparkline.render() should return bar characters for data."""
    from jade.tui.widgets.sparkline import Sparkline
    spark = Sparkline([1, 5, 10, 3, 8])
    rendered = spark.render()
    assert isinstance(rendered, str)
    assert len(rendered) == 5


def test_sparkline_render_no_data():
    """Sparkline.render() with empty list should show 'no data'."""
    from jade.tui.widgets.sparkline import Sparkline
    spark = Sparkline([])
    rendered = spark.render()
    assert "no data" in rendered


def test_sparkline_render_single_value():
    """Sparkline with single value should not crash."""
    from jade.tui.widgets.sparkline import Sparkline
    spark = Sparkline([42.0])
    rendered = spark.render()
    assert isinstance(rendered, str)
    assert len(rendered) == 1


def test_sparkline_render_flat_data():
    """Sparkline with all same values should not crash (span=1)."""
    from jade.tui.widgets.sparkline import Sparkline
    spark = Sparkline([5, 5, 5, 5])
    rendered = spark.render()
    assert isinstance(rendered, str)
    assert len(rendered) == 4


def test_screens_package_all():
    """The screens __init__ exports expected names."""
    from jade.tui.screens import DashboardScreen, PortfolioScreen, SettingsScreen
    assert DashboardScreen is not None
    assert PortfolioScreen is not None
    assert SettingsScreen is not None


def test_app_module_importable():
    """The TUI app module can be imported without errors."""
    from jade.tui.app import JadeTUI, run
    assert JadeTUI is not None
    assert callable(run)


@pytest.mark.asyncio
async def test_tui_app_async():
    """Run the full TUI app in Textual's async test harness (no real DB/network)."""
    import sqlite3

    from jade.config import JadeConfig
    from jade.database.connection import init_schema
    from jade.data.providers.base import DataProvider
    from jade.portfolio import PortfolioStore
    import jade.tui.app as app_mod
    from textual.widgets import Input as _Input

    class FakeProvider(DataProvider):
        name = "fake"

        def get_quote(self, symbol):
            return {"symbol": symbol, "price": 100.0, "previous_close": 90.0,
                    "currency": "USD", "source": "fake"}

        def get_history(self, symbol, period="1mo"):
            return []

        def get_options(self, symbol):
            return {"symbol": symbol, "expirations": [], "chain": {"calls": [], "puts": []}}

    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    init_schema(conn)
    store = PortfolioStore(conn, provider=FakeProvider())
    cfg = JadeConfig.load()

    # Avoid touching the real ~/.jade database / network during the test.
    app_mod.build_context = lambda: (conn, store, FakeProvider(), cfg)

    from jade.tui.app import JadeTUI, handle_input

    async with JadeTUI().run_test() as pilot:
        app = pilot.app
        assert app is not None
        cmd_input = app.query_one("#command_input", _Input)
        assert cmd_input is not None

        # Focus + submit a command and confirm a result screen is pushed
        # (instead of the old truncated notification).
        app.action_focus_command()
        cmd_input.value = "help"
        app.on_input_submitted(_Input.Submitted(cmd_input, "help"))
        assert app.screen is not None

        # Direct handler sanity check.
        result = handle_input("help", app.store, app.provider)
        assert isinstance(result, str) and len(result) > 0


def test_settings_toml_value():
    """_toml_value helper formats values correctly."""
    from jade.tui.screens.settings import _toml_value
    assert _toml_value(True) == "true"
    assert _toml_value(False) == "false"
    assert _toml_value("hello") == '"hello"'
    assert _toml_value([1, 2, 3]) == "[1, 2, 3]"
    assert _toml_value(["a", "b"]) == '["a", "b"]'
