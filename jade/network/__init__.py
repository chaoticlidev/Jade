"""Network audit subpackage for Jade.

Exposes the ``AuditedSession`` used to log (and optionally enforce) all
outbound HTTP traffic for verifiable zero-telemetry behaviour.
"""
from .audit import (
    ALLOWED_DOMAINS,
    DEFAULT_AUDIT_LOG_PATH,
    AuditedSession,
    get_audited_session,
    log_request,
)

__all__ = [
    "ALLOWED_DOMAINS",
    "DEFAULT_AUDIT_LOG_PATH",
    "AuditedSession",
    "get_audited_session",
    "log_request",
]
