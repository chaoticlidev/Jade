"""Tests for the options scanner (OptionsScanner)."""
from __future__ import annotations


def test_scan_no_expirations(provider):
    """Scanner should return None when there are no expirations."""
    from jade.portfolio.options_scanner import OptionsScanner

    scanner = OptionsScanner(provider)
    result = scanner.scan("AAPL")
    # FakeProvider returns empty expirations
    assert result is None


def test_scan_with_data():
    """Scanner should return filtered results with sufficient options data."""
    from jade.portfolio.options_scanner import OptionsScanner

    class RichProvider:
        name = "rich"

        def get_quote(self, symbol):
            return {"symbol": symbol, "price": 100.0}

        def get_history(self, symbol, period="1mo"):
            return []

        def get_options(self, symbol):
            return {
                "symbol": symbol,
                "expirations": ["2024-07-19", "2024-08-16"],
                "chain": {
                    "calls": [
                        # bid=4.80, ask=4.82 → spread=0.02 <= 0.07 → included
                        {"strike": 100, "last_price": 4.81, "bid": 4.80, "ask": 4.82,
                         "volume": 1500, "open_interest": 5000},
                        # bid=1.80, ask=1.81 → spread=0.01 <= 0.07 → included
                        {"strike": 110, "last_price": 1.80, "bid": 1.80, "ask": 1.81,
                         "volume": 800, "open_interest": 3000},
                        # bid=2.90, ask=2.95 → spread=0.05 <= 0.07 → included
                        {"strike": 105, "last_price": 2.92, "bid": 2.90, "ask": 2.95,
                         "volume": 2000, "open_interest": 10000},
                    ],
                    "puts": [],
                },
            }

    scanner = OptionsScanner(RichProvider())
    result = scanner.scan("AAPL")
    assert result is not None
    assert result.ticker == "AAPL"
    assert result.expiration == "2024-07-19"
    # All three calls meet OI and volume and spread criteria
    assert len(result.strikes) == 3
    assert result.strikes[0]["strike"] == 100


def test_scan_with_specific_expiration():
    """Scanner should respect the expiration_date parameter."""
    from jade.portfolio.options_scanner import OptionsScanner

    class CustomProvider:
        name = "custom"

        def get_quote(self, symbol):
            return {"symbol": symbol, "price": 100.0}

        def get_history(self, symbol, period="1mo"):
            return []

        def get_options(self, symbol):
            return {
                "symbol": symbol,
                "expirations": ["2024-07-19", "2024-08-16"],
                "chain": {"calls": [], "puts": []},
            }

    scanner = OptionsScanner(CustomProvider())
    result = scanner.scan("AAPL", expiration_date="2024-08-16")
    assert result is not None
    assert result.expiration == "2024-08-16"


def test_scan_filters_by_spread():
    """Calls with wide bid-ask spreads should be filtered out."""
    from jade.portfolio.options_scanner import OptionsScanner

    class WideSpreadProvider:
        name = "wide"

        def get_quote(self, symbol):
            return {"symbol": symbol, "price": 100.0}

        def get_history(self, symbol, period="1mo"):
            return []

        def get_options(self, symbol):
            return {
                "symbol": symbol,
                "expirations": ["2024-07-19"],
                "chain": {
                    "calls": [
                        {"strike": 100, "last_price": 5.0, "bid": 2.0, "ask": 10.0,
                         "volume": 1500, "open_interest": 5000},
                    ],
                    "puts": [],
                },
            }

    scanner = OptionsScanner(WideSpreadProvider())
    result = scanner.scan("AAPL")
    # bid=2, ask=10, spread=8 > MAX_BID_ASK_SPREAD (0.07) → filtered out
    assert result is None or len(result.strikes) == 0
