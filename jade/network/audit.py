"""Network transparency / audit logging for Jade.

Routes outbound HTTP through an ``AuditedSession`` that records every request
to ``~/.jade/network_audit.log`` (with secrets redacted) and can optionally
enforce a domain whitelist. This is the verifiable "zero telemetry" guarantee.

``AuditedSession`` extends ``requests.Session`` directly so it passes
type checks in libraries like yfinance (which call
``isinstance(session, requests.Session)``). All HTTP methods (``get``,
``post``, etc.) route through the overridden ``request()`` method,
which logs the URL (secrets redacted) before forwarding to the real
``requests.Session.request()``.
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import requests

# Only these domains are permitted. Everything else is logged as
# non-whitelisted (and blocked when enforce_whitelist=True).
ALLOWED_DOMAINS = [
    "query1.finance.yahoo.com",
    "query2.finance.yahoo.com",
    "query3.finance.yahoo.com",
    "finance.yahoo.com",
    "www.alphavantage.co",
    "api.alphavantage.co",
    "api.telegram.org",
    "discord.com",
    "api.openai.com",
    "openrouter.ai",
    "api.anthropic.com",
    "api.deepseek.com",
    "integrate.api.nvidia.com",
    "open.bigmodel.cn",
    "api.moonshot.cn",
    "dashscope.aliyuncs.com",
    "api.mistral.ai",
    "generativelanguage.googleapis.com",
    "api.groq.com",
    "api.ant-ling.com",
    "api.frankfurter.dev",
    "api.exchangerate.fun",
    "localhost",
    "127.0.0.1",
]

DEFAULT_AUDIT_LOG_PATH = Path.home() / ".jade" / "network_audit.log"


def _redact_url(url: str) -> str:
    """Redact every query parameter except a small known-safe allowlist."""
    from ..redaction import redact_url

    return redact_url(url)


def _is_allowed(domain: Optional[str]) -> bool:
    if not domain:
        return False
    domain = domain.lower()
    return any(domain == allowed or domain.endswith("." + allowed) for allowed in ALLOWED_DOMAINS)


def is_allowed(domain: str) -> bool:
    """Public wrapper — returns True if *domain* is in the whitelist."""
    return _is_allowed(domain)


def _extract_domain(url: str) -> str:
    """Parse a URL and return the hostname."""
    try:
        return urlparse(url).hostname or ""
    except Exception:
        return ""


def log_request(method: str, url: str, audit_log_path: Path = DEFAULT_AUDIT_LOG_PATH) -> None:
    """Append a single request line to the audit log (secrets redacted)."""
    try:
        audit_log_path.parent.mkdir(parents=True, exist_ok=True)
        parsed = urlparse(url)
        domain = parsed.hostname or "unknown"
        safe_url = _redact_url(url)
        allowed = _is_allowed(domain)
        from datetime import datetime

        ts = datetime.now().isoformat(timespec="seconds")
        line = (
            f"[{ts}] {method.upper()} {safe_url}\n"
            f"  domain={domain} whitelisted={allowed}"
            + ("  \u26a0\ufe0f UNWHITELISTED" if not allowed else "")
            + "\n"
        )
        with open(audit_log_path, "a", encoding="utf-8") as fh:
            fh.write(line)
    except Exception:
        pass


class AuditedSession(requests.Session):
    """A ``requests.Session`` subclass that logs every request (secrets redacted).

    Inherits from ``requests.Session`` so it passes ``isinstance()`` checks
    used by yfinance and other libraries.  The overridden ``request()`` method
    logs each outbound call (domain, URL with secrets redacted) to
    ``~/.jade/network_audit.log`` before forwarding to the real transport.
    """

    def __init__(
        self,
        enforce_whitelist: bool = False,
        enabled: bool = True,
        audit_log_path: Optional[str | Path] = None,
    ):
        super().__init__()
        self.enabled = enabled
        self.enforce_whitelist = enforce_whitelist
        self.audit_log_path = Path(audit_log_path) if audit_log_path else DEFAULT_AUDIT_LOG_PATH

    def request(self, method, url, **kwargs):  # type: ignore[override]
        if self.enabled:
            log_request(method, url, self.audit_log_path)
            domain = urlparse(url).hostname or "unknown"
            if self.enforce_whitelist and not _is_allowed(domain):
                raise PermissionError(f"Blocked non-whitelisted domain: {domain}")
        return super().request(method, url, **kwargs)


def get_audited_session(enforce_whitelist: bool = False, enabled: bool = True) -> AuditedSession:
    return AuditedSession(enforce_whitelist=enforce_whitelist, enabled=enabled)
