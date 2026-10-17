"""Tests for portfolio tracking and analytics."""
from __future__ import annotations


def test_add_and_list_positions(conn, provider):
    from jade.portfolio import PortfolioStore

    store = PortfolioStore(conn, provider=provider)
    store.add_position("AAPL", 10, 150.0)
    positions = store.list_positions()
    assert positions[0].symbol == "AAPL"
    assert positions[0].quantity == 10


def test_value_calculation(conn, provider):
    from jade.portfolio import PortfolioStore

    store = PortfolioStore(conn, provider=provider)
    store.add_position("AAPL", 10, 90.0)
    value = store.value()
    # price 100 * 10 = 1000
    assert value["total_value"] == 1000.0
    assert value["total_gain"] == 100.0


def test_volume_anomaly_detection(conn, provider):
    from jade.portfolio import PortfolioStore

    store = PortfolioStore(conn, provider=provider)
    result = store.check_volume_anomaly("AAPL")
    assert result is not None
    assert result["is_anomaly"] is True  # 5000 vs baseline ~1000 -> z > 2


def test_allocation(conn, provider):
    from jade.portfolio import PortfolioAnalytics, PortfolioStore

    store = PortfolioStore(conn, provider=provider)
    store.add_position("AAPL", 10, 90.0)
    value = store.value()
    alloc = PortfolioAnalytics(conn).allocation(value)
    assert alloc[0]["symbol"] == "AAPL"
    assert alloc[0]["allocation_percent"] == 100.0
