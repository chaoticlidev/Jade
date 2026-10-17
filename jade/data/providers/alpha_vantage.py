"""Alpha Vantage market data provider (optional, requires API key)."""
from __future__ import annotations

from .base import DataProvider


class AlphaVantageProvider(DataProvider):
    name = "alpha_vantage"

    def __init__(self, api_key: str, session=None):
        """
        Parameters
        ----------
        api_key:
            Alpha Vantage API key.
        session:
            An ``AuditedSession`` (or ``requests.Session``) to pass to the
            alpha_vantage library so all HTTP traffic is audited.
        """
        self.api_key = api_key
        self._session = session

    def _client(self):
        from alpha_vantage.timeseries import TimeSeries
        from alpha_vantage.fundamentaldata import FundamentalData

        kwargs = {"key": self.api_key, "output_format": "pandas"}
        if self._session is not None:
            kwargs["session"] = self._session
        return TimeSeries(**kwargs), FundamentalData(**kwargs)

    def get_quote(self, symbol: str) -> dict:
        ts, _ = self._client()
        data, _ = ts.get_quote_endpoint(symbol=symbol)
        row = data.iloc[0]
        price = float(row.get("05. price", 0))
        previous_close = float(row.get("08. previous close", 0))
        return {
            "symbol": symbol,
            "price": price,
            "previous_close": previous_close,
            "currency": "USD",
            "source": self.name,
        }

    def get_history(self, symbol: str, period: str = "1mo") -> list[dict]:
        from alpha_vantage.timeseries import TimeSeries

        kwargs = {"key": self.api_key, "output_format": "pandas"}
        if self._session is not None:
            kwargs["session"] = self._session
        ts = TimeSeries(**kwargs)
        size = "compact" if period in ("5d", "1mo") else "full"
        data, _ = ts.get_daily(symbol=symbol, outputsize=size)
        rows = []
        for ts_idx, row in data.iterrows():
            rows.append(
                {
                    "symbol": symbol,
                    "timestamp": ts_idx.strftime("%Y-%m-%d %H:%M:%S"),
                    "open": float(row.get("1. open", 0)),
                    "high": float(row.get("2. high", 0)),
                    "low": float(row.get("3. low", 0)),
                    "close": float(row.get("4. close", 0)),
                    "volume": float(row.get("5. volume", 0)),
                    "source": self.name,
                }
            )
        return rows

    def get_options(self, symbol: str) -> dict:
        # Alpha Vantage does not provide options chains on the free tier.
        return {"symbol": symbol, "expirations": [], "chain": {"calls": [], "puts": []}}
