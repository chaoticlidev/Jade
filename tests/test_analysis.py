"""Tests for portfolio performance analytics (PerformanceMetrics, PortfolioAnalytics)."""
from __future__ import annotations

import pytest


def test_metrics_insufficient_data(conn):
    """metrics() with fewer than 2 closes should return empty metrics."""
    from jade.portfolio.analysis import PortfolioAnalytics

    analytics = PortfolioAnalytics(conn)
    metrics = analytics.metrics("AAPL")
    assert metrics.daily_return == 0.0
    assert metrics.sharpe == 0.0
    assert metrics.max_drawdown == 0.0


def test_metrics_basic(conn):
    """metrics() with price history should compute returns, Sharpe, drawdown."""
    from jade.portfolio.analysis import PortfolioAnalytics

    # Insert price history (prices going up)
    prices = [100.0, 102.0, 101.0, 105.0, 110.0]
    for i, p in enumerate(prices):
        conn.execute(
            "INSERT INTO price_history (symbol, timestamp, close, volume) "
            "VALUES ('AAPL', ?, ?, 1000)",
            (f"2024-06-{i+1:02d} 00:00:00", p),
        )
    conn.commit()

    analytics = PortfolioAnalytics(conn)
    metrics = analytics.metrics("AAPL")
    assert metrics.daily_return != 0.0
    assert metrics.sharpe != 0.0  # Positive trend
    assert metrics.max_drawdown > 0.0  # There was a dip from 102 to 101


def test_metrics_declining(conn):
    """metrics() with declining prices should show negative returns."""
    from jade.portfolio.analysis import PortfolioAnalytics

    prices = [100.0, 98.0, 95.0, 92.0, 90.0]
    for i, p in enumerate(prices):
        conn.execute(
            "INSERT INTO price_history (symbol, timestamp, close, volume) "
            "VALUES ('GOOGL', ?, ?, 1000)",
            (f"2024-06-{i+1:02d} 00:00:00", p),
        )
    conn.commit()

    analytics = PortfolioAnalytics(conn)
    metrics = analytics.metrics("GOOGL")
    assert metrics.daily_return < 0.0  # Negative trend


def test_metrics_zero_std(conn):
    """metrics() with constant prices should have zero Sharpe (std=0)."""
    from jade.portfolio.analysis import PortfolioAnalytics

    for i in range(5):
        conn.execute(
            "INSERT INTO price_history (symbol, timestamp, close, volume) "
            "VALUES ('STABLE', ?, 100.0, 1000)",
            (f"2024-06-{i+1:02d} 00:00:00",),
        )
    conn.commit()

    analytics = PortfolioAnalytics(conn)
    metrics = analytics.metrics("STABLE")
    assert metrics.sharpe == 0.0  # std=0


# ── _returns helper ──────────────────────────────────────────────────────────

def test_returns_static_method():
    from jade.portfolio.analysis import PortfolioAnalytics

    returns = PortfolioAnalytics._returns([100.0, 110.0, 121.0])
    assert len(returns) == 2
    assert returns[0] == pytest.approx(0.10)  # (110-100)/100  # noqa: F821
    assert returns[1] == pytest.approx(0.10)  # (121-110)/110


def test_returns_empty_short():
    from jade.portfolio.analysis import PortfolioAnalytics

    assert PortfolioAnalytics._returns([100.0]) == []
    assert PortfolioAnalytics._returns([]) == []


def test_returns_zero_division():
    """If a price is 0, division is skipped (returns empty)."""
    from jade.portfolio.analysis import PortfolioAnalytics

    returns = PortfolioAnalytics._returns([0.0, 100.0])
    # _returns skips division when closes[i-1] is falsy (0.0)
    assert len(returns) == 0


def test_allocation(conn, provider):
    """allocation() should compute percentage breakdown."""
    from jade.portfolio import PortfolioStore, PortfolioAnalytics

    store = PortfolioStore(conn, provider=provider)
    store.add_position("AAPL", 10, 150.0)  # Value: 10*100 = 1000
    store.add_position("GOOGL", 5, 2000.0)  # Value: 5*100 = 500
    value = store.value()
    analytics = PortfolioAnalytics(conn)
    alloc = analytics.allocation(value)
    # AAPL: 1000 / 1500 = 66.7%, GOOGL: 500 / 1500 = 33.3%
    assert alloc[0]["symbol"] == "AAPL"
    assert alloc[0]["allocation_percent"] == pytest.approx(66.7, rel=0.1)  # noqa: F821
    assert alloc[1]["symbol"] == "GOOGL"
    assert alloc[1]["allocation_percent"] == pytest.approx(33.3, rel=0.1)  # noqa: F821


def test_allocation_empty():
    """allocation() with no value should return empty list."""
    from jade.portfolio.analysis import PortfolioAnalytics

    analytics = PortfolioAnalytics(None)  # type: ignore[arg-type]
    result = analytics.allocation({"total_value": 0.0, "positions": []})
    assert result == []


def test_allocation_single_position(conn, provider):
    """Single position should be 100%."""
    from jade.portfolio import PortfolioStore, PortfolioAnalytics

    store = PortfolioStore(conn, provider=provider)
    store.add_position("AAPL", 10, 150.0)
    value = store.value()
    analytics = PortfolioAnalytics(conn)
    alloc = analytics.allocation(value)
    assert len(alloc) == 1
    assert alloc[0]["allocation_percent"] == 100.0
