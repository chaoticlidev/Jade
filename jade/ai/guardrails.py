"""Three-policy guardrails for AI tool use and generated content."""
from __future__ import annotations

import re
from enum import Enum

from .tools import TOOL_REGISTRY, ToolSpec

DEFAULT_DISCLAIMER = (
    "This information is generated for guidance only. Verify it before making "
    "financial decisions."
)

_DENY_VERBS = ("delete", "remove", "drop", "erase", "wipe", "purge", "truncate")
_CONFIRM_VERBS = ("update", "modify", "change", "edit", "set", "add", "create", "insert", "import")
_MUTATING_PREFIXES = ("set_", "add_", "update_", "delete_", "remove_", "create_", "write_")


class GuardrailDecision(str, Enum):
    ALLOW = "allow"
    DENY = "deny"
    CONFIRM = "confirm"


_SEVERITY = {
    GuardrailDecision.ALLOW: 0,
    GuardrailDecision.CONFIRM: 1,
    GuardrailDecision.DENY: 2,
}


def _verb_pattern(verbs: tuple[str, ...]) -> re.Pattern[str]:
    return re.compile(r"\b(?:" + "|".join(verbs) + r")\b", re.IGNORECASE)


_DENY_PATTERN = _verb_pattern(_DENY_VERBS)
_CONFIRM_PATTERN = _verb_pattern(_CONFIRM_VERBS)


class AIGuardrails:
    """Capability, action, and content policies for the assistant.

    Capability rejects anything that is not a registered read-only tool.
    Action blocks destructive verbs and asks for confirmation before changes.
    Content caps generated text and attaches a standing disclaimer.
    """

    def __init__(
        self,
        max_content_chars: int = 5000,
        disclaimer: str = DEFAULT_DISCLAIMER,
    ):
        if max_content_chars < len(disclaimer):
            raise ValueError("max_content_chars must fit the disclaimer.")
        self.max_content_chars = max_content_chars
        self.disclaimer = disclaimer

    def check_capability(self, tool_name: str) -> GuardrailDecision:
        spec = TOOL_REGISTRY.get(tool_name)
        if spec is None or not spec.read_only:
            return GuardrailDecision.DENY
        if tool_name.lower().startswith(_MUTATING_PREFIXES):
            return GuardrailDecision.DENY
        return GuardrailDecision.ALLOW

    def allowed_tools(self) -> list[ToolSpec]:
        """Return the tool specs the capability policy permits."""
        return [
            spec
            for spec in TOOL_REGISTRY.values()
            if self.check_capability(spec.name) == GuardrailDecision.ALLOW
        ]

    def check_action(self, text: str) -> GuardrailDecision:
        if _DENY_PATTERN.search(text):
            return GuardrailDecision.DENY
        if _CONFIRM_PATTERN.search(text):
            return GuardrailDecision.CONFIRM
        return GuardrailDecision.ALLOW

    def check_content(self, text: str) -> GuardrailDecision:
        if len(text) > self.max_content_chars:
            return GuardrailDecision.CONFIRM
        return GuardrailDecision.ALLOW

    def apply_content(self, text: str) -> str:
        """Return text capped at the limit with the disclaimer appended once."""
        if self.disclaimer in text and len(text) <= self.max_content_chars:
            return text
        separator = "\n\n"
        budget = self.max_content_chars - len(self.disclaimer) - len(separator)
        trimmed = text[:budget].rstrip()
        if self.disclaimer in trimmed:
            trimmed = trimmed.replace(self.disclaimer, "").rstrip()
        return f"{trimmed}{separator}{self.disclaimer}"

    def check(
        self,
        tool_name: str | None = None,
        action: str | None = None,
        content: str | None = None,
    ) -> GuardrailDecision:
        """Combine the policies and return the most restrictive decision."""
        decisions: list[GuardrailDecision] = []
        if tool_name is not None:
            decisions.append(self.check_capability(tool_name))
        if action is not None:
            decisions.append(self.check_action(action))
        if content is not None:
            decisions.append(self.check_content(content))
        if not decisions:
            return GuardrailDecision.ALLOW
        return max(decisions, key=lambda decision: _SEVERITY[decision])
