"""Tests for the TUI anomaly screen."""
from __future__ import annotations

from jade.tui.screens import AnomalyScreen


def test_app_exposes_anomaly_binding_and_action():
    from jade.tui.app import JadeTUI

    keys = [binding.key for binding in JadeTUI.BINDINGS]
    assert "n" in keys
    assert hasattr(JadeTUI, "action_switch_anomaly")


def test_screen_bindings_include_help_and_back():
    keys = {binding.key for binding in AnomalyScreen.BINDINGS}
    assert "question_mark" in keys
    assert "escape" in keys
