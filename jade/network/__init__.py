"""Network audit and boundary enforcement for Jade.

``AuditedSession`` records outbound requests for zero-telemetry verification;
``SecureSession`` enforces HTTPS-only, host-allowlisted traffic.
"""
from __future__ import annotations

from .audit import (
    ALLOWED_DOMAINS,
    DEFAULT_AUDIT_LOG_PATH,
    AuditedSession,
    get_audited_session,
    log_request,
)
from .secure import BlockedRequestError, SecureAuditedSession, SecureSession, host_matches

__all__ = [
    "ALLOWED_DOMAINS",
    "DEFAULT_AUDIT_LOG_PATH",
    "AuditedSession",
    "BlockedRequestError",
    "SecureSession",
    "SecureAuditedSession",
    "get_audited_session",
    "host_matches",
    "log_request",
]
