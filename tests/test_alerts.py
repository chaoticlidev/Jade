"""Tests for the alert rule engine."""
from __future__ import annotations


def test_alert_fires_and_marks(conn, provider):
    from jade.alerts import AlertRules

    rules = AlertRules(conn)
    rules.add_rule("AAPL", "above", 95.0)
    fired = rules.evaluate({"symbol": "AAPL", "price": 100.0, "previous_close": 90.0})
    assert len(fired) == 1
    rules.mark_triggered(fired[0]["id"])
    # No longer fires after being marked triggered.
    assert rules.evaluate({"symbol": "AAPL", "price": 100.0}) == []


def test_alert_no_fire_below_threshold(conn, provider):
    from jade.alerts import AlertRules

    rules = AlertRules(conn)
    rules.add_rule("AAPL", "above", 200.0)
    assert rules.evaluate({"symbol": "AAPL", "price": 100.0}) == []
