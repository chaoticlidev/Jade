"""Tests for capability, action, and content guardrails."""
from __future__ import annotations

from jade.ai.guardrails import AIGuardrails, GuardrailDecision
from jade.ai.tools import TOOL_REGISTRY, ToolSpec


def test_delete_action_is_denied():
    assert AIGuardrails().check_action("delete transaction") == GuardrailDecision.DENY


def test_update_action_requires_confirmation():
    guardrails = AIGuardrails()
    assert guardrails.check_action("update transaction") == GuardrailDecision.CONFIRM
    assert guardrails.check_action("set a goal") == GuardrailDecision.CONFIRM


def test_read_only_action_is_allowed():
    guardrails = AIGuardrails()
    assert guardrails.check_action("show my expenses") == GuardrailDecision.ALLOW
    assert guardrails.check_action("what is my net worth") == GuardrailDecision.ALLOW


def test_capability_allows_registered_read_only_tools():
    assert AIGuardrails().check_capability("get_net_worth") == GuardrailDecision.ALLOW


def test_capability_denies_unknown_and_mutating_tools():
    guardrails = AIGuardrails()
    assert guardrails.check_capability("set_net_worth") == GuardrailDecision.DENY
    assert guardrails.check_capability("unknown_tool") == GuardrailDecision.DENY

    original = TOOL_REGISTRY["get_goals"]
    try:
        TOOL_REGISTRY["get_goals"] = ToolSpec(
            name="get_goals",
            description="probe",
            parameters=(),
            handler=original.handler,
            read_only=False,
        )
        assert guardrails.check_capability("get_goals") == GuardrailDecision.DENY
    finally:
        TOOL_REGISTRY["get_goals"] = original


def test_content_over_limit_needs_confirmation():
    guardrails = AIGuardrails()
    assert guardrails.check_content("x" * 5000) == GuardrailDecision.ALLOW
    assert guardrails.check_content("x" * 5001) == GuardrailDecision.CONFIRM


def test_apply_content_caps_length_and_appends_disclaimer_once():
    guardrails = AIGuardrails()
    result = guardrails.apply_content("data " * 2000)
    assert len(result) <= 5000
    assert guardrails.disclaimer in result
    assert result.count(guardrails.disclaimer) == 1

    again = guardrails.apply_content(result)
    assert again == result


def test_combined_check_returns_most_restrictive_decision():
    guardrails = AIGuardrails()
    assert (
        guardrails.check(tool_name="get_expenses", action="delete all", content="ok")
        == GuardrailDecision.DENY
    )
    assert (
        guardrails.check(tool_name="get_expenses", action="show", content="x" * 6000)
        == GuardrailDecision.CONFIRM
    )
    assert guardrails.check() == GuardrailDecision.ALLOW
