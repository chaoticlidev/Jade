"""Tests for failure classification."""
from __future__ import annotations

import socket

import requests

from jade.ai.errors import (
    Availability,
    ProviderAuthError,
    ProviderRateLimitError,
    ProviderUnavailableError,
)
from jade.ai.providers import classify_failure
from jade.network.secure import BlockedRequestError


def test_connection_errors_are_network_unavailable():
    for error in (
        requests.ConnectionError("offline"),
        requests.Timeout("slow"),
        socket.gaierror("no dns"),
    ):
        assert classify_failure(error) == Availability.NETWORK_UNAVAILABLE


def test_rate_limit_and_server_errors_are_temporarily_unavailable():
    assert classify_failure(ProviderRateLimitError("429")) == Availability.TEMPORARILY_UNAVAILABLE
    assert (
        classify_failure(ProviderUnavailableError("503"))
        == Availability.TEMPORARILY_UNAVAILABLE
    )


def test_not_configured_is_distinct():
    error = ProviderUnavailableError("missing", availability=Availability.NOT_CONFIGURED)
    assert classify_failure(error) == Availability.NOT_CONFIGURED
    assert classify_failure(BlockedRequestError("blocked")) == Availability.NOT_CONFIGURED


def test_auth_error_is_its_own_state():
    assert classify_failure(ProviderAuthError("bad key")) == Availability.AUTH_INVALID


def test_generic_error_defaults_to_temporary():
    assert classify_failure(ValueError("unexpected")) == Availability.TEMPORARILY_UNAVAILABLE
