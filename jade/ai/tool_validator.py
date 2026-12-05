"""Argument validation and safe execution for read-only tools."""
from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict, dataclass, field
from typing import Any

from ..formatting import sanitize_json
from .tools import TOOL_REGISTRY, ToolSpec


@dataclass
class ToolResult:
    """Outcome of validating and running a tool call."""

    success: bool
    tool: str
    data: Any = None
    error: str | None = None
    arguments: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ToolValidationError(ValueError):
    """Raised for invalid tool arguments."""


def _coerce(value: Any, target: type, name: str) -> Any:
    if value is None:
        raise ToolValidationError(f"Argument '{name}' may not be null.")
    if target is str:
        return value if isinstance(value, str) else str(value)
    if target is bool:
        if isinstance(value, bool):
            return value
        lowered = str(value).strip().lower()
        if lowered in {"true", "1", "yes"}:
            return True
        if lowered in {"false", "0", "no"}:
            return False
        raise ToolValidationError(f"Argument '{name}' expects a boolean, got {value!r}.")
    if target is int:
        if isinstance(value, bool):
            raise ToolValidationError(f"Argument '{name}' expects an integer, got {value!r}.")
        try:
            return int(value)
        except (TypeError, ValueError) as exc:
            raise ToolValidationError(
                f"Argument '{name}' expects an integer, got {value!r}."
            ) from exc
    if target is float:
        try:
            return float(value)
        except (TypeError, ValueError) as exc:
            raise ToolValidationError(
                f"Argument '{name}' expects a number, got {value!r}."
            ) from exc
    raise ToolValidationError(f"Argument '{name}' has unsupported type {target!r}.")


class ToolValidator:
    """Validate arguments before a tool touches the database."""

    def validate_arguments(self, spec: ToolSpec, arguments: dict[str, Any]) -> ToolResult:
        """Coerce values, fill defaults, and reject unknown or missing arguments."""
        unknown = sorted(set(arguments) - spec.parameter_names)
        if unknown:
            return ToolResult(
                success=False,
                tool=spec.name,
                error=f"Unknown argument(s) for {spec.name}: {', '.join(unknown)}.",
                arguments=dict(arguments),
            )

        resolved: dict[str, Any] = {}
        for parameter in spec.parameters:
            if parameter.name in arguments:
                try:
                    resolved[parameter.name] = _coerce(
                        arguments[parameter.name], parameter.type, parameter.name
                    )
                except ToolValidationError as exc:
                    return ToolResult(
                        success=False, tool=spec.name, error=str(exc), arguments=dict(arguments)
                    )
            elif parameter.required:
                return ToolResult(
                    success=False,
                    tool=spec.name,
                    error=f"Missing required argument '{parameter.name}'.",
                    arguments=dict(arguments),
                )
            elif parameter.has_default:
                resolved[parameter.name] = parameter.default
        return ToolResult(success=True, tool=spec.name, arguments=resolved)

    def run(
        self, spec: ToolSpec, arguments: dict[str, Any] | None, conn: sqlite3.Connection
    ) -> ToolResult:
        """Validate, execute, and normalize failures into ``success=False``."""
        checked = self.validate_arguments(spec, arguments or {})
        if not checked.success:
            return checked
        try:
            data = sanitize_json(spec.handler(conn, checked.arguments))
            json.dumps(data, allow_nan=False)
        except Exception as exc:  # noqa: BLE001 - tool failures must not escape
            return ToolResult(
                success=False,
                tool=spec.name,
                error=f"{type(exc).__name__}: {exc}",
                arguments=checked.arguments,
            )
        return ToolResult(
            success=True, tool=spec.name, data=data, arguments=checked.arguments
        )

    def run_named(
        self, tool_name: str, arguments: dict[str, Any] | None, conn: sqlite3.Connection
    ) -> ToolResult:
        spec = TOOL_REGISTRY.get(tool_name)
        if spec is None:
            return ToolResult(
                success=False, tool=tool_name, error=f"Unknown tool: {tool_name}."
            )
        return self.run(spec, arguments, conn)
