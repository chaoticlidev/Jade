"""Centralized redaction for secrets in text and URLs."""
from __future__ import annotations

import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

SECRET_PARAM_NAMES = frozenset(
    {
        "apikey", "api_key", "api-key", "key", "token", "access_token",
        "authorization", "auth", "password", "passphrase", "secret",
        "client_secret", "x-api-key", "x-goog-api-key",
    }
)

_SAFE_PARAM_NAMES = frozenset(
    {"base", "quote", "function", "interval", "period", "symbol", "date", "limit"}
)

_SECRET_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?i)(Bearer\s+)[A-Za-z0-9._\-]+"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(api[_-]?key\s*[:=]\s*[\"']?)[A-Za-z0-9._\-]+"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(x-api-key\s*[:=]\s*[\"']?)[A-Za-z0-9._\-]+"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(x-goog-api-key\s*[:=]\s*[\"']?)[A-Za-z0-9._\-]+"), r"\1[REDACTED]"),
    (re.compile(r"AIza[A-Za-z0-9_\-]{20,}"), "[REDACTED]"),
    (re.compile(r"(?i)(authorization\s*[:=]\s*[\"']?)[A-Za-z0-9._\- ]+"), r"\1[REDACTED]"),
    (re.compile(r"(bot\d+:)[A-Za-z0-9._\-]+"), r"\1[REDACTED]"),
    (re.compile(r"sk-[A-Za-z0-9._\-]{8,}"), "[REDACTED]"),
)


def redact_text(text: str) -> str:
    """Mask credential-shaped substrings in arbitrary text."""
    result = text or ""
    for pattern, replacement in _SECRET_PATTERNS:
        result = pattern.sub(replacement, result)
    return result


def redact_url(url: str) -> str:
    """Mask all query parameters except a small explicit allowlist."""
    try:
        parts = urlsplit(url)
        pairs = [
            (name, "[REDACTED]" if name.lower() not in _SAFE_PARAM_NAMES else value)
            for name, value in parse_qsl(parts.query, keep_blank_values=True)
        ]
        query = urlencode(pairs, doseq=True)
        path = parts.path
        if path.startswith("/bot") and ":" in path[4:]:
            token = path[4:].split("/")[0]
            path = path.replace(token, "[REDACTED]", 1)
        return urlunsplit((parts.scheme, parts.netloc, path, query, parts.fragment))
    except Exception:
        return url


# Backward-compatible names for modules that imported these helpers earlier.
redact_secrets = redact_text
