"""Tests for the TUI assistant screen."""
from __future__ import annotations

import sqlite3
from unittest.mock import MagicMock

import pytest
from textual.widgets import Input as TextualInput

from jade.config import JadeConfig
from jade.database.connection import init_schema
from jade.tui.screens import AssistantScreen


def test_app_exposes_assistant_binding_and_action():
    from jade.tui.app import JadeTUI

    keys = [binding.key for binding in JadeTUI.BINDINGS]
    assert "a" in keys
    assert hasattr(JadeTUI, "action_switch_assistant")


def test_screen_bindings_include_help_and_back():
    keys = {binding.key for binding in AssistantScreen.BINDINGS}
    assert "question_mark" in keys
    assert "escape" in keys


@pytest.mark.asyncio
async def test_assistant_screen_handles_question(monkeypatch):
    from jade.tui.app import JadeTUI

    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    init_schema(conn)
    conn.execute(
        "INSERT INTO transactions (date, amount, type) VALUES ('2026-01-01', 100.0, 'income')"
    )
    conn.commit()
    from jade.portfolio import PortfolioStore

    cfg = JadeConfig.load()
    cfg.model_chain = None
    store = PortfolioStore(conn, provider=MagicMock())
    monkeypatch.setattr(
        "jade.tui.app.build_context", lambda: (conn, store, MagicMock(), cfg)
    )

    app = JadeTUI()
    async with app.run_test() as pilot:
        app.action_switch_assistant()
        await pilot.pause()
        assert isinstance(app.screen, AssistantScreen)
        prompt = app.screen.query_one("#assistant_input", TextualInput)
        assert prompt is not None
        app.screen.on_input_submitted(TextualInput.Submitted(prompt, "what is my net worth?"))
        await pilot.pause()
        answer = app.screen.query_one("#assistant_answer").renderable
        assert "100.0" in str(answer)
    conn.close()
