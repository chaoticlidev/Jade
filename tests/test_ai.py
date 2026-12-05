"""Tests for AI / Ollama integration (all network mocked)."""
from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest


# ── OllamaClient ─────────────────────────────────────────────────────────────

def test_ollama_client_construct():
    """OllamaClient can be constructed with default params."""
    from jade.ai.ollama import OllamaClient

    client = OllamaClient()
    assert client.base_url == "http://localhost:11434"
    assert client.model == "qwen2.5:1.5b"


def test_ollama_client_custom_url():
    from jade.ai.ollama import OllamaClient

    client = OllamaClient(base_url="http://myhost:8080", model="llama3")
    assert client.base_url == "http://myhost:8080"
    assert client.model == "llama3"


def test_ollama_complete_uses_session():
    """When session is provided, _post should use it."""
    from jade.ai.ollama import OllamaClient

    mock_session = MagicMock()
    mock_session.post.return_value.json.return_value = {
        "message": {"content": "Hello world"}
    }
    client = OllamaClient(session=mock_session)
    result = client.complete("Hi")
    assert result == "Hello world"
    mock_session.post.assert_called_once()
    # Verify URL
    args, kwargs = mock_session.post.call_args
    assert args[0] == "http://localhost:11434/api/chat"


def test_ollama_complete_with_system():
    """System prompt should be included in the messages."""
    from jade.ai.ollama import OllamaClient

    mock_session = MagicMock()
    mock_session.post.return_value.json.return_value = {
        "message": {"content": "Response"}
    }
    client = OllamaClient(session=mock_session)
    result = client.complete("User query", system="You are a helper")
    assert result == "Response"
    args, kwargs = mock_session.post.call_args
    payload = kwargs["json"]
    assert payload["messages"][0]["role"] == "system"
    assert payload["messages"][0]["content"] == "You are a helper"
    assert payload["messages"][1]["role"] == "user"


def test_ollama_complete_no_session_fallback():
    """Without session, complete should use requests.post."""
    from jade.ai.ollama import OllamaClient

    client = OllamaClient(session=None)
    # requests is imported inside _post, so we patch at the requests module level
    with patch("requests.post") as mock_post:
        mock_post.return_value.json.return_value = {
            "message": {"content": "Fake response"}
        }
        result = client.complete("Hi")
        assert result == "Fake response"
        mock_post.assert_called_once()


def test_ollama_classify_returns_category():
    """classify should extract the first word from the completion."""
    from jade.ai.ollama import OllamaClient

    mock_session = MagicMock()
    mock_session.post.return_value.json.return_value = {
        "message": {"content": "Food"}
    }
    client = OllamaClient(session=mock_session)
    result = client.classify("Pizza dinner")
    assert result == "Food"


def test_ollama_classify_empty_result():
    """classify should return None when completion is empty."""
    from jade.ai.ollama import OllamaClient

    mock_session = MagicMock()
    mock_session.post.return_value.json.return_value = {
        "message": {"content": ""}
    }
    client = OllamaClient(session=mock_session)
    result = client.classify("Something")
    assert result is None


def test_ollama_complete_empty_content():
    """complete should return empty string when no message content."""
    from jade.ai.ollama import OllamaClient

    mock_session = MagicMock()
    mock_session.post.return_value.json.return_value = {}
    client = OllamaClient(session=mock_session)
    result = client.complete("Hi")
    assert result == ""


# ── NLQueries ────────────────────────────────────────────────────────────────

def test_nlqueries_spending(conn):
    """Ask about spending should return categorized expenses."""
    from jade.ai.queries import NLQueries

    conn.execute(
        "INSERT INTO transactions (date, amount, type, category, description) "
        "VALUES ('2024-06-01', -50.0, 'expense', 'Food', 'Pizza')"
    )
    conn.execute(
        "INSERT INTO transactions (date, amount, type, category, description) "
        "VALUES ('2024-06-02', -30.0, 'expense', 'Transport', 'Uber')"
    )
    conn.commit()
    queries = NLQueries(conn)
    result = queries.ask("How much did I spend on food last month?")
    assert "Food" in result
    assert "$50" in result


def test_nlqueries_spending_all_categories(conn):
    """Spending query without specific category should return all."""
    from jade.ai.queries import NLQueries

    conn.execute(
        "INSERT INTO transactions (date, amount, type, category) "
        "VALUES ('2024-06-01', -50.0, 'expense', 'Food')"
    )
    conn.execute(
        "INSERT INTO transactions (date, amount, type, category) "
        "VALUES ('2024-06-02', -30.0, 'expense', 'Transport')"
    )
    conn.commit()
    queries = NLQueries(conn)
    result = queries.ask("spending by category")
    assert "Food" in result
    assert "Transport" in result


def test_nlqueries_spending_no_expenses(conn):
    """Spending query with no data should return appropriate message."""
    from jade.ai.queries import NLQueries

    queries = NLQueries(conn)
    result = queries.ask("spending by category")
    assert "No expenses found" in result


def test_nlqueries_portfolio_performance(conn):
    """Portfolio performance query should return high/low prices."""
    from jade.ai.queries import NLQueries

    conn.execute(
        "INSERT INTO price_history (symbol, timestamp, close, volume) "
        "VALUES ('AAPL', '2024-06-01 00:00:00', 150.0, 1000)"
    )
    conn.execute(
        "INSERT INTO price_history (symbol, timestamp, close, volume) "
        "VALUES ('AAPL', '2024-06-02 00:00:00', 155.0, 1200)"
    )
    conn.commit()
    queries = NLQueries(conn)
    result = queries.ask("portfolio performance ytd")
    assert "AAPL" in result
    assert "high" in result
    assert "low" in result


def test_nlqueries_portfolio_no_data(conn):
    """Portfolio query with no price history should return appropriate message."""
    from jade.ai.queries import NLQueries

    queries = NLQueries(conn)
    result = queries.ask("portfolio performance")
    assert "No price history yet" in result


def test_nlqueries_unknown_question(conn):
    """Unknown query should return a help message."""
    from jade.ai.queries import NLQueries

    queries = NLQueries(conn)
    result = queries.ask("What is the meaning of life?")
    assert "not sure" in result.lower()


def test_nlqueries_with_ollama(conn):
    """NLQueries with ollama instance does not affect rule-based paths."""
    from jade.ai.queries import NLQueries, OllamaClient

    mock_session = MagicMock()
    mock_session.post.return_value.json.return_value = {
        "message": {"content": "Ollama answer"}
    }
    ollama = OllamaClient(session=mock_session)

    # Spending query should use the rule-based path, not ollama
    queries = NLQueries(conn, ollama=ollama)
    result = queries.ask("spending by category")
    assert "No expenses found" in result  # Rule-based, not from ollama


# ── Insights ─────────────────────────────────────────────────────────────────

def test_insights_no_ollama(conn):
    """Insights without ollama should return basic summary."""
    from jade.ai.insights import Insights

    conn.execute(
        "INSERT INTO price_history (symbol, timestamp, close, volume) "
        "VALUES ('AAPL', '2024-06-01 00:00:00', 150.0, 1000)"
    )
    conn.execute(
        "INSERT INTO price_history (symbol, timestamp, close, volume) "
        "VALUES ('GOOGL', '2024-06-01 00:00:00', 2800.0, 500)"
    )
    conn.commit()
    insights = Insights(conn)
    result = insights.summarize_portfolio()
    assert "Tracking 2 symbols" in result
    assert "AAPL" in result
    assert "GOOGL" in result


def test_insights_no_data(conn):
    """Insights with no price history should show 0 symbols."""
    from jade.ai.insights import Insights

    insights = Insights(conn)
    result = insights.summarize_portfolio()
    assert "Tracking 0 symbols" in result


def test_insights_with_ollama(conn):
    """Insights with ollama should call ollama.complete."""
    from jade.ai.insights import Insights

    mock_ollama = MagicMock()
    mock_ollama.complete.return_value = "AI insight about your portfolio."

    conn.execute(
        "INSERT INTO price_history (symbol, timestamp, close, volume) "
        "VALUES ('AAPL', '2024-06-01 00:00:00', 150.0, 1000)"
    )
    conn.commit()
    insights = Insights(conn, ollama=mock_ollama)
    result = insights.summarize_portfolio()
    assert result == "AI insight about your portfolio."
    mock_ollama.complete.assert_called_once()


def test_insights_ollama_fallback(conn):
    """If ollama raises, fall back to basic summary."""
    from jade.ai.insights import Insights

    mock_ollama = MagicMock()
    mock_ollama.complete.side_effect = RuntimeError("Ollama down")

    conn.execute(
        "INSERT INTO price_history (symbol, timestamp, close, volume) "
        "VALUES ('AAPL', '2024-06-01 00:00:00', 150.0, 1000)"
    )
    conn.commit()
    insights = Insights(conn, ollama=mock_ollama)
    result = insights.summarize_portfolio()
    assert "Tracking 1 symbols" in result
