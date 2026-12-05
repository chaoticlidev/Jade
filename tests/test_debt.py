"""Tests for debt tracking."""
from __future__ import annotations

from jade.debt import DebtTracker


def test_add_and_list_debts(conn):
    tracker = DebtTracker(conn)
    first = tracker.add("Card", 1200.0, creditor="Bank", interest_rate=0.18, minimum_payment=40.0)
    second = tracker.add("Loan", 5000.0, minimum_payment=120.0)
    debts = tracker.list()
    assert [debt.id for debt in debts] == [first, second]
    assert debts[0].creditor == "Bank"
    assert debts[0].balance == 1200.0
    assert debts[1].interest_rate == 0.0


def test_summary_reports_total_and_debt_to_income(conn):
    tracker = DebtTracker(conn)
    tracker.add("Card", 1200.0, minimum_payment=40.0)
    tracker.add("Loan", 5000.0, minimum_payment=120.0)
    summary = tracker.summary(annual_income=48000.0)
    assert summary["count"] == 2
    assert summary["total_debt"] == 6200.0
    assert summary["monthly_payments"] == 160.0
    assert summary["debt_to_income"] == 0.04


def test_summary_without_income_has_no_ratio(conn):
    tracker = DebtTracker(conn)
    tracker.add("Card", 100.0, minimum_payment=10.0)
    summary = tracker.summary()
    assert summary["debt_to_income"] is None
    assert summary["annual_income"] is None


def test_empty_summary(conn):
    summary = DebtTracker(conn).summary()
    assert summary["count"] == 0
    assert summary["total_debt"] == 0.0
