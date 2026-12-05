"""Tests for persistent cost accounting and the monthly budget guard."""
from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

from jade.ai.errors import Availability, ProviderRateLimitError
from jade.ai.providers import CostTracker


def _clock(month: str):
    return lambda: datetime.strptime(month, "%Y-%m").replace(tzinfo=timezone.utc)


def test_records_period_and_lifetime(tmp_path):
    tracker = CostTracker(tmp_path / "costs.json", now=_clock("2026-01"))
    tracker.record(0.25)
    tracker.record(0.75)
    assert tracker.period_spent == pytest.approx(1.0)
    assert tracker.lifetime_spent == pytest.approx(1.0)

    reloaded = CostTracker(tmp_path / "costs.json", now=_clock("2026-01"))
    assert reloaded.lifetime_spent == pytest.approx(1.0)


def test_period_rolls_over_on_utc_month_change(tmp_path):
    tracker = CostTracker(tmp_path / "costs.json", now=_clock("2026-01"))
    tracker.record(2.0)

    rolled = CostTracker(tmp_path / "costs.json", now=_clock("2026-02"))
    assert rolled.period_spent == 0.0
    assert rolled.lifetime_spent == pytest.approx(2.0)


def test_corrupt_json_is_quarantined_and_reset(tmp_path):
    path = tmp_path / "costs.json"
    path.write_text("{not json", encoding="utf-8")

    tracker = CostTracker(path, now=_clock("2026-03"))
    assert tracker.period_spent == 0.0
    assert (tmp_path / "costs.json.corrupt").exists()
    assert json.loads(path.read_text(encoding="utf-8"))["period"] == "2026-03"


def test_monthly_limit_blocks_with_clear_message(tmp_path):
    tracker = CostTracker(tmp_path / "costs.json", monthly_limit=0.50, now=_clock("2026-04"))
    tracker.record(0.50)
    with pytest.raises(ProviderRateLimitError) as exc:
        tracker.check_limit()
    assert "Monthly cost limit" in str(exc.value)
    assert exc.value.availability == Availability.TEMPORARILY_UNAVAILABLE


def test_no_limit_never_blocks(tmp_path):
    tracker = CostTracker(tmp_path / "costs.json", now=_clock("2026-04"))
    tracker.record(100.0)
    tracker.check_limit()
