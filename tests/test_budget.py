"""Tests for budget / expense tracking (BudgetTracker, Categorizer, BudgetReports)."""
from __future__ import annotations

import pytest


# ── BudgetTracker ────────────────────────────────────────────────────────────

def test_add_expense(conn):
    from jade.budget import BudgetTracker

    tracker = BudgetTracker(conn)
    tracker.add_expense("2024-06-01", 50.0, "Food", "Pizza dinner")
    expenses = tracker.list_expenses()
    assert len(expenses) == 1
    assert expenses[0].amount == 50.0
    assert expenses[0].category == "Food"
    assert expenses[0].description == "Pizza dinner"


def test_add_expense_default_category(conn):
    from jade.budget import BudgetTracker

    tracker = BudgetTracker(conn, default_category="Misc")
    tracker.add_expense("2024-06-01", 25.0)  # No category specified
    expenses = tracker.list_expenses()
    assert expenses[0].category == "Misc"


def test_list_expenses_returns_empty(conn):
    from jade.budget import BudgetTracker

    tracker = BudgetTracker(conn)
    assert tracker.list_expenses() == []


def test_list_expenses_limit(conn):
    from jade.budget import BudgetTracker

    tracker = BudgetTracker(conn)
    for i in range(10):
        tracker.add_expense(f"2024-06-{i+1:02d}", float(i + 1), "Food")
    assert len(tracker.list_expenses(limit=3)) == 3


def test_spend_by_category(conn):
    from jade.budget import BudgetTracker

    tracker = BudgetTracker(conn)
    tracker.add_expense("2024-06-01", 50.0, "Food")
    tracker.add_expense("2024-06-02", 30.0, "Transport")
    tracker.add_expense("2024-06-03", 20.0, "Food")
    by_cat = tracker.spend_by_category()
    assert by_cat["Food"] == 70.0
    assert by_cat["Transport"] == 30.0


def test_spend_by_category_month_filter(conn):
    from jade.budget import BudgetTracker

    tracker = BudgetTracker(conn)
    tracker.add_expense("2024-06-01", 50.0, "Food")
    tracker.add_expense("2024-07-01", 100.0, "Food")
    by_cat = tracker.spend_by_category("2024-06")
    assert by_cat["Food"] == 50.0


def test_spend_by_category_no_results(conn):
    from jade.budget import BudgetTracker

    tracker = BudgetTracker(conn)
    by_cat = tracker.spend_by_category("2099-01")
    assert by_cat == {}


# ── Categorizer ──────────────────────────────────────────────────────────────

def test_categorize_food_keywords(conn):
    from jade.budget import BudgetTracker, Categorizer

    tracker = BudgetTracker(conn)
    cat = Categorizer(tracker)
    assert cat.categorize("Pizza restaurant") == "Food"
    assert cat.categorize("Coffee shop") == "Food"
    assert cat.categorize("Grocery store") == "Food"


def test_categorize_transport(conn):
    from jade.budget import BudgetTracker, Categorizer

    tracker = BudgetTracker(conn)
    cat = Categorizer(tracker)
    assert cat.categorize("Uber ride") == "Transport"
    assert cat.categorize("Gas station") == "Transport"


def test_categorize_utilities(conn):
    from jade.budget import BudgetTracker, Categorizer

    tracker = BudgetTracker(conn)
    cat = Categorizer(tracker)
    assert cat.categorize("Electric bill") == "Utilities"
    assert cat.categorize("Internet provider") == "Utilities"


def test_categorize_entertainment(conn):
    from jade.budget import BudgetTracker, Categorizer

    tracker = BudgetTracker(conn)
    cat = Categorizer(tracker)
    assert cat.categorize("Netflix subscription") == "Entertainment"
    assert cat.categorize("Movie tickets") == "Entertainment"


def test_categorize_shopping(conn):
    from jade.budget import BudgetTracker, Categorizer

    tracker = BudgetTracker(conn)
    cat = Categorizer(tracker)
    assert cat.categorize("Amazon order") == "Shopping"
    assert cat.categorize("Clothing store") == "Shopping"


def test_categorize_health(conn):
    from jade.budget import BudgetTracker, Categorizer

    tracker = BudgetTracker(conn)
    cat = Categorizer(tracker)
    assert cat.categorize("Pharmacy") == "Health"
    assert cat.categorize("Doctor visit") == "Health"


def test_categorize_unknown_falls_to_default(conn):
    from jade.budget import BudgetTracker, Categorizer

    tracker = BudgetTracker(conn, default_category="Other")
    cat = Categorizer(tracker)
    assert cat.categorize("Something completely random") == "Other"


def test_categorize_case_insensitive(conn):
    from jade.budget import BudgetTracker, Categorizer

    tracker = BudgetTracker(conn)
    cat = Categorizer(tracker)
    assert cat.categorize("AMAZON PRIME") == "Shopping"


def test_categorize_with_ollama_fallback(conn):
    """If Ollama is provided, it should be called for unknown descriptions."""
    from jade.budget import BudgetTracker, Categorizer

    tracker = BudgetTracker(conn)

    class FakeOllama:
        def classify(self, text):
            return "CustomCat"

    cat = Categorizer(tracker, ollama=FakeOllama())
    assert cat.categorize("weird expense") == "CustomCat"


def test_categorize_ollama_fallback_exception(conn):
    """If Ollama raises, fall back to default category."""
    from jade.budget import BudgetTracker, Categorizer

    tracker = BudgetTracker(conn)

    class BrokenOllama:
        def classify(self, text):
            raise RuntimeError("Ollama down")

    cat = Categorizer(tracker, ollama=BrokenOllama())
    assert cat.categorize("weird expense") == "Uncategorized"


# ── BudgetReports ────────────────────────────────────────────────────────────

def test_monthly_summary(conn):
    from jade.budget import BudgetTracker, BudgetReports

    tracker = BudgetTracker(conn)
    tracker.add_expense("2024-06-01", 50.0, "Food")
    tracker.add_expense("2024-06-02", 30.0, "Transport")
    reports = BudgetReports(tracker)
    summary = reports.monthly_summary("2024-06")
    assert summary["month"] == "2024-06"
    assert summary["total"] == 80.0
    assert summary["by_category"]["Food"] == 50.0
    assert summary["by_category"]["Transport"] == 30.0


def test_monthly_summary_empty_month(conn):
    from jade.budget import BudgetTracker, BudgetReports

    tracker = BudgetTracker(conn)
    reports = BudgetReports(tracker)
    summary = reports.monthly_summary("2099-01")
    assert summary["total"] == 0.0
    assert summary["by_category"] == {}


def test_top_categories(conn):
    from jade.budget import BudgetTracker, BudgetReports

    tracker = BudgetTracker(conn)
    tracker.add_expense("2024-06-01", 50.0, "Food")
    tracker.add_expense("2024-06-02", 100.0, "Transport")
    tracker.add_expense("2024-06-03", 20.0, "Food")
    reports = BudgetReports(tracker)
    top = reports.top_categories()
    assert top[0][0] == "Transport"  # Highest total
    assert top[0][1] == 100.0
    assert top[1][0] == "Food"
    assert top[1][1] == 70.0


def test_top_categories_with_limit(conn):
    from jade.budget import BudgetTracker, BudgetReports

    tracker = BudgetTracker(conn)
    for cat in ["A", "B", "C", "D"]:
        tracker.add_expense("2024-06-01", 10.0, cat)
    reports = BudgetReports(tracker)
    top = reports.top_categories(limit=2)
    assert len(top) == 2
