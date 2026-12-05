"""HTTPS-only session with strict host verification.

``SecureSession`` is a drop-in ``requests.Session`` subclass that rejects any
request before it reaches the network when the scheme or host violates the
configured boundary. Redirects are validated too, so an allowed host cannot
bounce a request to an attacker-controlled domain.
"""
from __future__ import annotations

from collections.abc import Iterable, Iterator
from pathlib import Path
from urllib.parse import urlsplit

import requests

LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})


class BlockedRequestError(PermissionError):
    """Raised when a request would leave the configured network boundary."""


def _normalized_host(host: str) -> str:
    return host.strip().lower().rstrip(".")


def host_matches(host: str, allowed_hosts: Iterable[str]) -> bool:
    """Return True for an exact match or a dot-delimited suffix match.

    ``evil-openai.com`` does not match ``openai.com`` because the suffix must
    begin at a label boundary; ``api.openai.com`` does match.
    """
    candidate = _normalized_host(host)
    if not candidate:
        return False
    for allowed in allowed_hosts:
        rule = _normalized_host(allowed)
        if not rule:
            continue
        if candidate == rule or candidate.endswith("." + rule):
            return True
    return False


class SecureSession(requests.Session):
    """A requests session restricted to HTTPS and explicitly allowed hosts."""

    def __init__(
        self,
        allowed_hosts: Iterable[str] = (),
        enforce_https: bool = True,
        allow_localhost_http: bool = True,
    ):
        super().__init__()
        self.allowed_hosts = tuple(allowed_hosts)
        self.enforce_https = enforce_https
        self.allow_localhost_http = allow_localhost_http

    def _validate_url(self, url: str) -> None:
        try:
            parsed = urlsplit(url)
            host = _normalized_host(parsed.hostname or "")
            scheme = parsed.scheme.lower()
        except (TypeError, ValueError) as exc:
            raise BlockedRequestError(f"Malformed URL rejected: {url!r}") from exc

        if not host:
            raise BlockedRequestError(f"URL has no host: {url!r}")

        is_local = host in LOCAL_HOSTS
        if self.enforce_https and scheme != "https":
            if not (scheme == "http" and self.allow_localhost_http and is_local):
                raise BlockedRequestError(
                    f"Blocked non-HTTPS request to {host!r} (scheme={scheme!r})"
                )

        if is_local:
            return
        if not host_matches(host, self.allowed_hosts):
            raise BlockedRequestError(f"Blocked host not in allowlist: {host!r}")

    def request(self, method, url, **kwargs):  # type: ignore[override]
        self._validate_url(url)
        return super().request(method, url, **kwargs)

    def send(self, request, **kwargs):  # type: ignore[override]
        # Covers callers that build a PreparedRequest and call send() directly.
        self._validate_url(request.url)
        return super().send(request, **kwargs)

    def resolve_redirects(self, resp, req, **kwargs) -> Iterator:  # type: ignore[override]
        for redirect in super().resolve_redirects(resp, req, **kwargs):
            target = getattr(redirect, "url", None) or getattr(
                getattr(redirect, "request", None), "url", ""
            )
            self._validate_url(target)
            yield redirect


class SecureAuditedSession(SecureSession):
    """SecureSession that also records requests through the audit logger.

    Used by ``build_context`` so enabling network auditing never weakens the
    HTTPS/host boundary.
    """

    def __init__(
        self,
        allowed_hosts: Iterable[str] = (),
        enforce_https: bool = True,
        allow_localhost_http: bool = True,
        audit_enabled: bool = True,
        enforce_whitelist: bool = False,
        audit_log_path: str | Path | None = None,
    ):
        super().__init__(allowed_hosts, enforce_https, allow_localhost_http)
        from .audit import DEFAULT_AUDIT_LOG_PATH

        self.audit_enabled = audit_enabled
        self.enforce_whitelist = enforce_whitelist
        self.audit_log_path = Path(audit_log_path) if audit_log_path else DEFAULT_AUDIT_LOG_PATH

    def request(self, method, url, **kwargs):  # type: ignore[override]
        # Validate before logging so a blocked URL is never written to disk.
        self._validate_url(url)
        if self.audit_enabled:
            from .audit import is_allowed, log_request

            log_request(method, url, self.audit_log_path)
            if self.enforce_whitelist:
                from urllib.parse import urlsplit

                host = (urlsplit(url).hostname or "").lower()
                if not is_allowed(host):
                    raise PermissionError(f"Blocked non-whitelisted domain: {host}")
        return requests.Session.request(self, method, url, **kwargs)


def get_secure_session(
    allowed_hosts: Iterable[str] = (),
    enforce_https: bool = True,
    allow_localhost_http: bool = True,
) -> SecureSession:
    """Factory for a configured :class:`SecureSession`."""
    return SecureSession(
        allowed_hosts=allowed_hosts,
        enforce_https=enforce_https,
        allow_localhost_http=allow_localhost_http,
    )
