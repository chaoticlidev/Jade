"""Database package.

Connection and schema helpers live in :mod:`jade.database.connection` so there
is a single implementation. This module re-exports them for callers that use
``from jade.database import get_connection``.
"""
from __future__ import annotations

from .connection import DatabaseEncryptionError, get_connection, init_schema
from .migration import MigrationResult, migrate, read_schema_version

__all__ = [
    "DatabaseEncryptionError",
    "MigrationResult",
    "get_connection",
    "init_schema",
    "migrate",
    "read_schema_version",
]
