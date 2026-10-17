"""Tests for financial goal tracking (GoalTracker)."""
from __future__ import annotations


def test_set_goal(conn):
    from jade.portfolio.goals import GoalTracker

    tracker = GoalTracker(conn)
    tracker.set("Retirement", 1_000_000.0, 100_000.0)
    goals = tracker.list_goals()
    assert len(goals) == 1
    assert goals[0].name == "Retirement"
    assert goals[0].target == 1_000_000.0
    assert goals[0].current == 100_000.0


def test_update_goal(conn):
    from jade.portfolio.goals import GoalTracker

    tracker = GoalTracker(conn)
    tracker.set("Emergency Fund", 50_000.0, 10_000.0)
    tracker.update("Emergency Fund", 25_000.0)
    goals = tracker.list_goals()
    assert goals[0].current == 25_000.0


def test_set_goal_updates_existing(conn):
    """Setting a goal with the same name should update it (upsert)."""
    from jade.portfolio.goals import GoalTracker

    tracker = GoalTracker(conn)
    tracker.set("Vacation", 10_000.0, 2_000.0)
    tracker.set("Vacation", 15_000.0, 5_000.0)  # Upsert
    goals = tracker.list_goals()
    assert len(goals) == 1
    assert goals[0].target == 15_000.0
    assert goals[0].current == 5_000.0


def test_list_goals_empty(conn):
    from jade.portfolio.goals import GoalTracker

    tracker = GoalTracker(conn)
    assert tracker.list_goals() == []


def test_multiple_goals(conn):
    from jade.portfolio.goals import GoalTracker

    tracker = GoalTracker(conn)
    tracker.set("Goal A", 1000.0)
    tracker.set("Goal B", 2000.0)
    tracker.set("Goal C", 3000.0)
    assert len(tracker.list_goals()) == 3


def test_goal_zero_target(conn):
    """Zero target should not cause errors."""
    from jade.portfolio.goals import GoalTracker

    tracker = GoalTracker(conn)
    tracker.set("Free Goal", 0.0)
    goals = tracker.list_goals()
    assert goals[0].target == 0.0


def test_goal_default_current(conn):
    """Current should default to 0.0 when not provided."""
    from jade.portfolio.goals import GoalTracker

    tracker = GoalTracker(conn)
    tracker.set("New Goal", 5000.0)
    assert tracker.list_goals()[0].current == 0.0
