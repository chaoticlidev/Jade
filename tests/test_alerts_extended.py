"""Extended tests for the alert rule engine (pct_change, volume_spike, etc.)."""
from __future__ import annotations


def test_alert_below_fires(conn):
    from jade.alerts import AlertRules

    rules = AlertRules(conn)
    rules.add_rule("AAPL", "below", 105.0)
    fired = rules.evaluate({"symbol": "AAPL", "price": 100.0, "previous_close": 110.0})
    assert len(fired) == 1


def test_alert_below_not_fired(conn):
    from jade.alerts import AlertRules

    rules = AlertRules(conn)
    rules.add_rule("AAPL", "below", 50.0)
    fired = rules.evaluate({"symbol": "AAPL", "price": 100.0})
    assert fired == []


def test_alert_pct_change_fires_above_threshold(conn):
    from jade.alerts import AlertRules

    rules = AlertRules(conn)
    rules.add_rule("AAPL", "pct_change", 5.0)  # Trigger if change >= 5%
    # price 100, prev 90 → change = 11.1% → should fire
    fired = rules.evaluate({"symbol": "AAPL", "price": 100.0, "previous_close": 90.0})
    assert len(fired) == 1


def test_alert_pct_change_below_threshold(conn):
    from jade.alerts import AlertRules

    rules = AlertRules(conn)
    rules.add_rule("AAPL", "pct_change", 20.0)  # Trigger if change >= 20%
    # price 100, prev 90 → change = 11.1% → should NOT fire
    fired = rules.evaluate({"symbol": "AAPL", "price": 100.0, "previous_close": 90.0})
    assert fired == []


def test_alert_pct_change_negative(conn):
    """pct_change should also fire on large negative moves."""
    from jade.alerts import AlertRules

    rules = AlertRules(conn)
    rules.add_rule("AAPL", "pct_change", 10.0)
    # price drops from 100 to 80 → -20% → abs(-20) >= 10 → should fire
    fired = rules.evaluate({"symbol": "AAPL", "price": 80.0, "previous_close": 100.0})
    assert len(fired) == 1


def test_alert_volume_spike_fires(conn):
    from jade.alerts import AlertRules

    rules = AlertRules(conn)
    rules.add_rule("AAPL", "volume_spike", 2.0)  # Trigger if z_score >= 2.0
    fired = rules.evaluate({"symbol": "AAPL", "price": 100.0, "z_score": 3.5})
    assert len(fired) == 1


def test_alert_volume_spike_no_fire(conn):
    from jade.alerts import AlertRules

    rules = AlertRules(conn)
    rules.add_rule("AAPL", "volume_spike", 2.0)
    fired = rules.evaluate({"symbol": "AAPL", "price": 100.0, "z_score": 1.0})
    assert fired == []


def test_alert_different_symbol_no_fire(conn):
    """Alert for one symbol should not fire for another symbol."""
    from jade.alerts import AlertRules

    rules = AlertRules(conn)
    rules.add_rule("AAPL", "above", 95.0)
    fired = rules.evaluate({"symbol": "GOOGL", "price": 100.0})
    assert fired == []


def test_alert_mark_triggered(conn):
    """After mark_triggered, the same rule should not fire again."""
    from jade.alerts import AlertRules

    rules = AlertRules(conn)
    rules.add_rule("AAPL", "above", 95.0)
    fired = rules.evaluate({"symbol": "AAPL", "price": 100.0})
    assert len(fired) == 1
    assert fired[0]["triggered"] == 0
    rules.mark_triggered(fired[0]["id"])
    # Re-evaluate — should not fire
    fired2 = rules.evaluate({"symbol": "AAPL", "price": 100.0})
    assert fired2 == []


def test_alert_list_rules(conn):
    from jade.alerts import AlertRules

    rules = AlertRules(conn)
    rules.add_rule("AAPL", "above", 100.0)
    rules.add_rule("GOOGL", "below", 2000.0)
    all_rules = rules.list_rules()
    assert len(all_rules) == 2
    assert all_rules[0]["symbol"] == "AAPL"
    assert all_rules[1]["symbol"] == "GOOGL"


def test_alert_list_rules_empty(conn):
    from jade.alerts import AlertRules

    rules = AlertRules(conn)
    assert rules.list_rules() == []


def test_alert_rule_with_threshold_zero(conn):
    """Rules with threshold=0 should not cause division errors."""
    from jade.alerts import AlertRules

    rules = AlertRules(conn)
    rules.add_rule("AAPL", "above", 0.0)
    fired = rules.evaluate({"symbol": "AAPL", "price": 100.0})
    assert len(fired) == 1  # 100 > 0


def test_alert_pct_change_no_previous_close(conn):
    """pct_change with no previous_close should not crash (uses price)."""
    from jade.alerts import AlertRules

    rules = AlertRules(conn)
    rules.add_rule("AAPL", "pct_change", 5.0)
    # No previous_close in quote
    fired = rules.evaluate({"symbol": "AAPL", "price": 100.0})
    assert fired == []  # No prev → prev=price → 0% change
