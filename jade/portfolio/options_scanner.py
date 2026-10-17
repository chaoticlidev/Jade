"""Options scanner (ported from scan_options.py) using the provider layer."""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass

# Ported trading rules.
MIN_OPEN_INTEREST = 1000
MIN_VOLUME = 500
MAX_BID_ASK_SPREAD = 0.07


@dataclass
class ScanResult:
    ticker: str
    expiration: str
    strikes: list[dict]


class OptionsScanner:
    def __init__(self, provider):
        self.provider = provider

    def scan(self, ticker: str, expiration_date: str | None = None) -> ScanResult | None:
        data = self.provider.get_options(ticker)
        expirations = data.get("expirations", [])
        if not expirations:
            return None
        if expiration_date and expiration_date in expirations:
            nearest = expiration_date
        else:
            nearest = expirations[0]
        calls = data.get("chain", {}).get("calls", [])
        good = [
            c
            for c in calls
            if c["open_interest"] >= MIN_OPEN_INTEREST
            and c["volume"] >= MIN_VOLUME
            and (c["ask"] - c["bid"]) <= MAX_BID_ASK_SPREAD
        ]
        good.sort(key=lambda c: abs(c["strike"] - (good[0]["strike"] if good else 0)))
        return ScanResult(ticker=ticker, expiration=nearest, strikes=good[:3])
