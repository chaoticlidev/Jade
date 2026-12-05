"""Assistant orchestration shared by the CLI, TUI, and GUI.

Every question is handled in isolation: no conversation history is stored.
The guardrails decide first, then local tools provide facts, then an optional
model produces the final text with a standing disclaimer.
"""
from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass
from typing import Any

from .errors import (
    AllProvidersUnavailable,
    Availability,
    availability_message,
)
from .guardrails import AIGuardrails, GuardrailDecision
from .providers.chain import ProviderChain
from .tool_validator import ToolValidator
from .tools import TOOL_REGISTRY, ToolSpec

AVAILABILITY_LABELS = {
    Availability.AVAILABLE: "Available",
    Availability.NOT_CONFIGURED: "Not Configured",
    Availability.NETWORK_UNAVAILABLE: "Network Unavailable",
    Availability.TEMPORARILY_UNAVAILABLE: "Temp Unavailable",
    Availability.AUTH_INVALID: "Not Configured",
}

_ROUTES: tuple[tuple[tuple[str, ...], str], ...] = (
    (("net worth", "networth"), "get_net_worth"),
    (
        ("spend by category", "category breakdown", "groceries", "dining", "transport"),
        "get_spending_by_category",
    ),
    (("expense", "spend", "spending", "purchase"), "get_expenses"),
    (("income", "salary", "earned"), "get_income"),
    (("debt", "owe", "loan"), "get_debts"),
    (("wishlist", "wish list"), "get_wishlists"),
    (("watchlist", "watching"), "get_watchlist"),
    (("position", "holdings", "portfolio"), "get_positions"),
    (("goal",), "get_goals"),
    (("transaction",), "get_transactions"),
)


@dataclass(frozen=True)
class AssistantResult:
    """One answer. No field stores prior exchanges."""

    question: str
    text: str
    blocked: bool
    availability: Availability

    @property
    def availability_label(self) -> str:
        return AVAILABILITY_LABELS[self.availability]

    def to_dict(self) -> dict[str, Any]:
        return {
            "question": self.question,
            "answer": self.text,
            "blocked": self.blocked,
            "availability": self.availability.value,
            "availability_label": self.availability_label,
        }


class Assistant:
    """Answer a single question using tools, guardrails, and a model chain."""

    def __init__(
        self,
        conn: sqlite3.Connection,
        chain: ProviderChain | None = None,
        guardrails: AIGuardrails | None = None,
        validator: ToolValidator | None = None,
    ):
        self.conn = conn
        self.chain = chain
        self.guardrails = guardrails or AIGuardrails()
        self.validator = validator or ToolValidator()
        self.last_availability: Availability | None = None

    # -- prompt -------------------------------------------------------------

    @staticmethod
    def tool_to_schema(spec: ToolSpec) -> dict[str, Any]:
        return {
            "name": spec.name,
            "description": spec.description,
            "parameters": [
                {
                    "name": parameter.name,
                    "type": parameter.type.__name__,
                    "required": parameter.required,
                    "default": parameter.default,
                    "description": parameter.description,
                }
                for parameter in spec.parameters
            ],
        }

    def tool_schemas(self) -> list[dict[str, Any]]:
        """Format allowed tools as a JSON schema for the system prompt."""
        return [self.tool_to_schema(spec) for spec in self.guardrails.allowed_tools()]

    def system_prompt(self) -> str:
        payload = {
            "role": "Jade financial assistant",
            "rules": [
                "Answer in plain text only.",
                "Do not emit tool calls, XML tags, or function calls.",
                "Local data is already supplied; never invent financial figures.",
                "Keep answers brief and factual.",
            ],
            "tools": self.tool_schemas(),
        }
        return json.dumps(payload, sort_keys=True)

    # -- availability -------------------------------------------------------

    def availability(self) -> Availability:
        if self.last_availability is not None:
            return self.last_availability
        if self.chain is None or not self.chain.providers:
            return Availability.NOT_CONFIGURED
        states = [provider.availability for provider in self.chain.providers]
        if any(state == Availability.AVAILABLE for state in states):
            return Availability.AVAILABLE
        if any(state == Availability.AUTH_INVALID for state in states):
            return Availability.AUTH_INVALID
        return Availability.NOT_CONFIGURED

    def status(self) -> dict[str, Any]:
        state = self.availability()
        return {
            "state": state.value,
            "label": AVAILABILITY_LABELS[state],
            "message": availability_message(state),
        }

    # -- answering ----------------------------------------------------------

    def _route_tool(self, question: str) -> str | None:
        lowered = question.lower()
        for keywords, tool_name in _ROUTES:
            if any(keyword in lowered for keyword in keywords):
                return tool_name
        return None

    def _format_tool_data(self, data: Any) -> str:
        if isinstance(data, dict):
            return ", ".join(f"{key}: {value}" for key, value in data.items())
        if isinstance(data, list):
            if not data:
                return "no data"
            return json.dumps(data[:5], default=str)
        return str(data)

    @staticmethod
    def _is_tool_call(text: str) -> bool:
        """Detect model output that requests a tool instead of answering."""
        return bool(
            re.search(
                r"<\s*/?\s*(?:[A-Za-z0-9_-]+:)?"
                r"(?:tool_call|invoke|parameter|function_call)\b",
                text or "",
                re.IGNORECASE,
            )
        )

    @staticmethod
    def _summarize_tool_data(tool_name: str | None, data: Any) -> str:
        """Render local tool data as a short answer when a model cannot."""
        if data is None:
            return "no data"
        if tool_name == "get_spending_by_category" and isinstance(data, list):
            if not data:
                return "No spending recorded by category."
            return "; ".join(
                f"{row.get('category', 'Uncategorized')}: ${float(row.get('total', 0)):,.2f}"
                for row in data
            )
        if tool_name == "get_expenses" and isinstance(data, list):
            if not data:
                return "No expenses recorded."
            total = sum(abs(float(row.get("amount", 0))) for row in data)
            return f"{len(data)} expenses totaling ${total:,.2f}."
        if tool_name == "get_net_worth" and isinstance(data, dict):
            return (
                f"Net worth: ${float(data.get('net_worth', 0)):,.2f} "
                f"(cash ${float(data.get('cash', 0)):,.2f}, "
                f"investments ${float(data.get('investments', 0)):,.2f})."
            )
        if isinstance(data, dict):
            return ", ".join(f"{key}: {value}" for key, value in data.items())
        if isinstance(data, list):
            return "no data" if not data else f"{len(data)} records found."
        return str(data)

    def ask(self, question: str) -> AssistantResult:
        """Process one question with no retained state."""
        self.last_availability = None
        text = (question or "").strip()
        if not text:
            return AssistantResult(
                question="",
                text=self.guardrails.apply_content("Ask a question about your finances."),
                blocked=False,
                availability=self.availability(),
            )

        decision = self.guardrails.check_action(text)
        if decision == GuardrailDecision.DENY:
            return AssistantResult(
                question=text,
                text="Blocked: destructive actions are not allowed.",
                blocked=True,
                availability=self.availability(),
            )

        tool_name = self._route_tool(text)
        facts = "no data"
        tool_data: Any = None
        if tool_name and tool_name in TOOL_REGISTRY:
            result = self.validator.run_named(tool_name, {}, self.conn)
            if result.success:
                tool_data = result.data
                facts = self._format_tool_data(result.data)
            else:
                facts = f"tool error: {result.error}"

        answer = facts
        if self.chain is not None and any(
            provider.configured for provider in self.chain.providers
        ):
            prompt = f"Local data: {facts}\n\nQuestion: {text}"
            try:
                generated = self.chain.generate(prompt, system=self.system_prompt())
                if self._is_tool_call(generated.response.text):
                    answer = self._summarize_tool_data(tool_name, tool_data)
                else:
                    answer = generated.response.text
            except AllProvidersUnavailable as exc:
                availability = self._availability_from_attempts(exc)
                self.last_availability = availability
                answer = (
                    f"{facts}\n\n{availability_message(availability)}"
                    if facts and facts != "no data"
                    else availability_message(availability)
                )
        else:
            self.last_availability = Availability.NOT_CONFIGURED

        return AssistantResult(
            question=text,
            text=self.guardrails.apply_content(answer),
            blocked=False,
            availability=self.availability(),
        )

    @staticmethod
    def _availability_from_attempts(error: AllProvidersUnavailable) -> Availability:
        if not error.attempts:
            return Availability.NOT_CONFIGURED
        states = [attempt.availability for attempt in error.attempts]
        for state in states:
            if state == Availability.NETWORK_UNAVAILABLE:
                return state
        for state in states:
            if state in (Availability.TEMPORARILY_UNAVAILABLE, Availability.AUTH_INVALID):
                return state
        return Availability.NOT_CONFIGURED
