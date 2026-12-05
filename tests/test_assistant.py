"""Tests for assistant orchestration, guardrails, and availability."""
from __future__ import annotations

from unittest.mock import MagicMock

from jade.ai.assistant import Assistant
from jade.ai.errors import Availability, ProviderRateLimitError
from jade.ai.guardrails import AIGuardrails
from jade.ai.providers import ModelProvider, ModelResponse, ProviderChain


class FakeProvider(ModelProvider):
    def __init__(self, name="openai", response=None, error=None):
        super().__init__(api_key="key", session=MagicMock())
        self.name = name
        self.model = "fake"
        self._response = response or ModelResponse("model answer", 0.0, "fake")
        self._error = error

    def generate(self, prompt, system=None):
        if self._error:
            raise self._error
        return self._response


def _seed(conn):
    conn.execute(
        "INSERT INTO transactions (date, amount, type, category, description) "
        "VALUES ('2026-01-01', 1000.0, 'income', 'Salary', 'Pay')"
    )
    conn.execute(
        "INSERT INTO transactions (date, amount, type, category, description) "
        "VALUES ('2026-01-02', -50.0, 'expense', 'Food', 'Lunch')"
    )
    conn.commit()


def test_allowed_tools_are_formatted_as_json_schema(conn):
    assistant = Assistant(conn=conn)
    schemas = assistant.tool_schemas()
    assert len(schemas) == len(AIGuardrails().allowed_tools())
    assert all(set(schema) == {"name", "description", "parameters"} for schema in schemas)
    assert "tools" in assistant.system_prompt()


def test_net_worth_answer_appends_disclaimer(conn):
    _seed(conn)
    result = Assistant(conn=conn).ask("what is my net worth?")
    assert result.blocked is False
    assert "950.0" in result.text
    assert AIGuardrails().disclaimer in result.text


def test_delete_question_is_blocked(conn):
    result = Assistant(conn=conn).ask("delete my transactions")
    assert result.blocked is True
    assert "Blocked" in result.text
    assert "950.0" not in result.text


def test_no_memory_between_questions(conn):
    _seed(conn)
    assistant = Assistant(conn=conn)
    first = assistant.ask("what is my net worth?")
    second = assistant.ask("show my income")
    assert "950.0" not in second.text
    assert "1000.0" in second.text
    assert first.question != second.question


def test_not_configured_availability_panel(conn):
    status = Assistant(conn=conn).status()
    assert status["label"] == "Not Configured"
    assert status["state"] == Availability.NOT_CONFIGURED.value


def test_all_providers_unavailable_shows_availability_message(conn):
    _seed(conn)
    chain = ProviderChain([FakeProvider(error=ProviderRateLimitError("429"))])
    result = Assistant(conn=conn, chain=chain).ask("what is my net worth?")
    assert result.blocked is False
    assert "temporarily unavailable" in result.text.lower()
    assert result.availability == Availability.TEMPORARILY_UNAVAILABLE


def test_configured_model_answer_is_used(conn):
    chain = ProviderChain([FakeProvider(response=ModelResponse("from model", 0.0, "fake"))])
    result = Assistant(conn=conn, chain=chain).ask("hello")
    assert "from model" in result.text
    assert AIGuardrails().disclaimer in result.text
