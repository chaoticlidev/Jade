"""The assistant must never display raw model tool-call markup."""
from __future__ import annotations

from jade.ai.assistant import Assistant
from jade.ai.providers import ModelProvider, ModelResponse, ProviderChain


class ToolCallProvider(ModelProvider):
    """A model that emits tool-call XML instead of prose."""

    def __init__(self):
        super().__init__(api_key="key", session=None)
        self.name = "ernie"
        self.model = "baidu/ernie-5.5-flash-preview:free"

    def generate(self, prompt, system=None):
        return ModelResponse(
            text=(
                "<ernie:tool_call>\n"
                '<invoke name="get_expenses">'
                '<parameter name="category">Groceries</parameter></invoke>\n'
                "</ernie:tool_call>"
            ),
            cost=0.0,
            model=self.model,
        )


def test_system_prompt_forbids_tool_call_markup(conn):
    prompt = Assistant(conn=conn).system_prompt()
    assert "plain text" in prompt.lower()
    assert "do not emit tool calls" in prompt.lower()


def test_tool_call_markup_is_replaced_with_formatted_local_answer(conn):
    conn.execute(
        "INSERT INTO transactions (date, amount, type, category, description) "
        "VALUES ('2026-11-01', -50.0, 'expense', 'Groceries', 'WHOLE FOODS')"
    )
    conn.execute(
        "INSERT INTO transactions (date, amount, type, category, description) "
        "VALUES ('2026-11-02', -25.0, 'expense', 'Groceries', 'TRADER JOES')"
    )
    conn.commit()

    chain = ProviderChain([ToolCallProvider()])
    result = Assistant(conn=conn, chain=chain).ask("how much do i spend on groceries")

    assert result.blocked is False
    assert "<ernie" not in result.text
    assert "<invoke" not in result.text
    assert "Groceries" in result.text
    assert "75" in result.text
    assert "Verify it before making financial decisions" in result.text
