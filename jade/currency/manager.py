"""Exchange rates from two keyless public APIs through SecureSession."""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from ..network.secure import SecureSession

PRIMARY_HOST = "api.frankfurter.dev"
FALLBACK_HOST = "api.exchangerate.fun"


class CurrencyError(RuntimeError):
    """Raised when neither exchange-rate source can provide a rate."""


class CurrencyManager:
    """Resolve and cache conversion rates for one hour."""

    def __init__(
        self,
        session=None,
        cache_file: str | Path | None = None,
        now=None,
        ttl_seconds: int = 3600,
        timeout: float = 10.0,
    ):
        self.session = session or SecureSession(allowed_hosts=[PRIMARY_HOST, FALLBACK_HOST])
        self.cache_file = Path(cache_file) if cache_file else None
        self._now = now or time.time
        self.ttl_seconds = ttl_seconds
        self.timeout = timeout
        self._cache: dict[str, tuple[float, float]] = {}
        self._load_cache()

    # -- cache --------------------------------------------------------------

    def _load_cache(self) -> None:
        if not self.cache_file or not self.cache_file.exists():
            return
        try:
            data = json.loads(self.cache_file.read_text(encoding="utf-8"))
            self._cache = {key: (float(ts), float(rate)) for key, (ts, rate) in data.items()}
        except Exception:  # noqa: BLE001 - cache corruption must not break conversion
            self._cache = {}

    def _save_cache(self) -> None:
        if not self.cache_file:
            return
        try:
            self.cache_file.parent.mkdir(parents=True, exist_ok=True)
            self.cache_file.write_text(
                json.dumps(self._cache, sort_keys=True), encoding="utf-8"
            )
        except OSError:
            pass

    def _cached(self, key: str) -> float | None:
        entry = self._cache.get(key)
        if entry is None:
            return None
        timestamp, rate = entry
        if self._now() - timestamp > self.ttl_seconds:
            self._cache.pop(key, None)
            return None
        return rate

    # -- rate lookup --------------------------------------------------------

    @staticmethod
    def _validate(code: str) -> str:
        normalized = (code or "").strip().upper()
        if len(normalized) != 3 or not normalized.isalpha():
            raise CurrencyError(f"Invalid currency code: {code!r}")
        return normalized

    def rate(self, base: str, quote: str) -> float:
        """Return the rate converting one unit of *base* into *quote*."""
        source = self._validate(base)
        target = self._validate(quote)
        if source == target:
            return 1.0

        key = f"{source}/{target}"
        cached = self._cached(key)
        if cached is not None:
            return cached

        errors: list[str] = []
        rate: float | None = None

        try:
            url = f"https://{PRIMARY_HOST}/v2/rate/{source.lower()}/{target.lower()}"
            response = self.session.get(url, timeout=self.timeout)
            if response.status_code >= 400:
                raise CurrencyError(f"primary returned HTTP {response.status_code}")
            payload = response.json()
            rate = float(payload["rate"])
        except Exception as exc:  # noqa: BLE001 - try the fallback source
            errors.append(f"primary: {type(exc).__name__}")

        if rate is None:
            try:
                url = f"https://{FALLBACK_HOST}/latest?base={source}"
                response = self.session.get(url, timeout=self.timeout)
                if response.status_code >= 400:
                    raise CurrencyError(f"fallback returned HTTP {response.status_code}")
                payload = response.json()
                rate = float(payload["rates"][target])
            except Exception as exc:  # noqa: BLE001 - report both failures together
                errors.append(f"fallback: {type(exc).__name__}")

        if rate is None or rate <= 0:
            raise CurrencyError("Unable to fetch exchange rate (" + ", ".join(errors) + ")")

        self._cache[key] = (self._now(), rate)
        self._save_cache()
        return rate

    def convert(self, amount: float, base: str, quote: str) -> dict[str, Any]:
        """Convert *amount* and return the amount, rate, and currencies."""
        rate = self.rate(base, quote)
        return {
            "amount": float(amount),
            "base": self._validate(base),
            "quote": self._validate(quote),
            "rate": rate,
            "converted": round(float(amount) * rate, 4),
        }
