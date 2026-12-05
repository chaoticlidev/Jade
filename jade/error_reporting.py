"""Local-only error reporting.

Tracebacks are written to ``~/.jade/errors/`` and never sent over the network.
Credentials embedded in exception text are masked before the report is saved.
"""
from __future__ import annotations

import json
import os
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .redaction import redact_text

DEFAULT_ERRORS_DIR = "~/.jade/errors"


def redact_secrets(text: str) -> str:
    """Compatibility wrapper around the shared redaction helper."""
    return redact_text(text)


class ErrorReporter:
    """Persist structured traceback reports under the user's Jade directory."""

    def __init__(self, errors_dir: str | Path | None = None, now=None):
        path = errors_dir or DEFAULT_ERRORS_DIR
        self.errors_dir = Path(os.path.expanduser(os.path.expandvars(str(path))))
        self._now = now or (lambda: datetime.now(timezone.utc))
        self._installed_hook = None

    def report(
        self,
        error: BaseException,
        context: dict[str, Any] | None = None,
    ) -> Path:
        """Write one JSON report and return its path."""
        moment = self._now()
        name = f"error_{moment.strftime('%Y%m%d_%H%M%S')}.json"
        self.errors_dir.mkdir(parents=True, exist_ok=True)
        path = self.errors_dir / name
        suffix = 1
        while path.exists():
            path = self.errors_dir / f"error_{moment.strftime('%Y%m%d_%H%M%S')}_{suffix}.json"
            suffix += 1

        traceback_text = "".join(
            traceback.format_exception(type(error), error, error.__traceback__)
        )
        message = redact_secrets(str(error))
        payload = {
            "timestamp": moment.isoformat(),
            "type": type(error).__name__,
            "message": message,
            "traceback": redact_secrets(traceback_text),
            "context": {
                key: redact_secrets(str(value)) for key, value in (context or {}).items()
            },
            "version": "1.0",
        }
        path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        return path

    def install_global_hook(self) -> None:
        """Report uncaught exceptions before delegating to the previous hook."""
        if self._installed_hook is not None:
            return
        previous = sys.excepthook
        reporter = self

        def hook(exc_type, exc_value, exc_traceback):
            if not issubclass(exc_type, (KeyboardInterrupt, SystemExit)):
                try:
                    reporter.report(exc_value, {"source": "unhandled"})
                except Exception:  # noqa: BLE001 - reporting must never escalate
                    pass
            if previous is not None:
                previous(exc_type, exc_value, exc_traceback)

        sys.excepthook = hook
        self._installed_hook = previous

    def restore_global_hook(self) -> None:
        if self._installed_hook is not None:
            sys.excepthook = self._installed_hook
            self._installed_hook = None


_DEFAULT_REPORTER = ErrorReporter()


def install_default_hook() -> None:
    """Install the process-wide reporter used by the CLI entry point."""
    _DEFAULT_REPORTER.install_global_hook()
