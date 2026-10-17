"""yfinance-based market data provider (fallback / default).

When audit mode is active, yfinance uses ``requests`` (not ``curl_cffi``)
so every outbound HTTP call can be recorded in the audit log.
"""
from __future__ import annotations

import math
import os
from typing import Optional

from .base import DataProvider


def _yf():
    import yfinance as yf

    return yf


def _safe_float(value, default: float = 0.0) -> float:
    try:
        f = float(value)
        return default if math.isnan(f) else f
    except (TypeError, ValueError, OverflowError):
        return default


def _safe_int(value, default: int = 0) -> int:
    try:
        f = float(value)
        return default if math.isnan(f) else int(f)
    except (TypeError, ValueError, OverflowError):
        return default


class YFinanceProvider(DataProvider):
    name = "yfinance"

    def __init__(self, audit_network: bool = False, session=None):
        """
        Parameters
        ----------
        audit_network:
            If *True* and no *session* is provided, create an
            ``AuditedSession`` internally to log outbound requests.
        session:
            An ``AuditedSession`` (or ``requests.Session``) to route all
            yfinance HTTP traffic through.  When provided, *audit_network*
            is ignored.
        """
        if session is not None:
            self._session = session
        elif audit_network:
            try:
                from ...network.audit import AuditedSession

                self._session = AuditedSession()
            except ImportError:
                self._session = None
        else:
            self._session = None

        if self._session is not None:
            os.environ["YF_DISABLE_CURL_CFFI"] = "1"

    def get_quote(self, symbol: str) -> dict:
        stock = _yf().Ticker(symbol, session=self._session)
        try:
            price = stock.fast_info.get("lastPrice")
        except Exception:
            price = None
        if not price:
            info = stock.info or {}
            price = (
                info.get("currentPrice")
                or info.get("regularMarketPrice")
                or info.get("regularMarketPreviousClose")
                or 0
            )
        previous_close = (stock.info or {}).get("regularMarketPreviousClose", price)
        return {
            "symbol": symbol,
            "price": _safe_float(price),
            "previous_close": _safe_float(previous_close),
            "currency": (stock.info or {}).get("currency", "USD"),
            "source": self.name,
        }

    def get_history(self, symbol: str, period: str = "1mo") -> list[dict]:
        stock = _yf().Ticker(symbol, session=self._session)
        hist = stock.history(period=period)
        rows = []
        for ts, row in hist.iterrows():
            rows.append(
                {
                    "symbol": symbol,
                    "timestamp": ts.strftime("%Y-%m-%d %H:%M:%S"),
                    "open": _safe_float(row.get("Open", 0)),
                    "high": _safe_float(row.get("High", 0)),
                    "low": _safe_float(row.get("Low", 0)),
                    "close": _safe_float(row.get("Close", 0)),
                    "volume": _safe_float(row.get("Volume", 0)),
                    "source": self.name,
                }
            )
        return rows

    def get_options(self, symbol: str) -> dict:
        stock = _yf().Ticker(symbol, session=self._session)
        expirations = list(stock.options)
        chain: dict[str, list[dict]] = {"calls": [], "puts": []}
        if expirations:
            nearest = expirations[0]
            opt = stock.option_chain(nearest)
            for kind, frame in (("calls", opt.calls), ("puts", opt.puts)):
                for _, r in frame.head(5).iterrows():
                    chain[kind].append(
                        {
                            "strike": _safe_float(r["strike"]),
                            "last_price": _safe_float(r.get("lastPrice", 0)),
                            "bid": _safe_float(r.get("bid", 0)),
                            "ask": _safe_float(r.get("ask", 0)),
                            "volume": _safe_int(r.get("volume", 0)),
                            "open_interest": _safe_int(r.get("openInterest", 0)),
                        }
                    )
        return {"symbol": symbol, "expirations": expirations, "chain": chain}
