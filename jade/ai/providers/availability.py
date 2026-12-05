"""Failure classification used for cooldowns and user-facing messages."""
from __future__ import annotations

import socket

import requests

from ...network.secure import BlockedRequestError
from ..errors import (
    Availability,
    ProviderAuthError,
    ProviderRateLimitError,
    ProviderUnavailableError,
)


def classify_failure(error: BaseException) -> Availability:
    """Map an exception to an availability state.

    Connection-level failures are distinguished from provider-side failures so
    the UI can tell the user whether to check their connection or try later.
    """
    if isinstance(error, ProviderAuthError):
        return Availability.AUTH_INVALID
    if isinstance(error, ProviderRateLimitError):
        return error.availability
    if isinstance(error, ProviderUnavailableError):
        return error.availability
    if isinstance(error, BlockedRequestError):
        return Availability.NOT_CONFIGURED
    if isinstance(
        error,
        (requests.ConnectionError, requests.Timeout, ConnectionError, OSError, socket.gaierror),
    ):
        return Availability.NETWORK_UNAVAILABLE
    if isinstance(error, requests.HTTPError):
        response = getattr(error, "response", None)
        status = getattr(response, "status_code", 0)
        if status == 429 or 500 <= status < 600:
            return Availability.TEMPORARILY_UNAVAILABLE
        if status in (401, 403):
            return Availability.AUTH_INVALID
    message = str(error).lower()
    if "not configured" in message or "api key" in message:
        return Availability.NOT_CONFIGURED
    return Availability.TEMPORARILY_UNAVAILABLE
