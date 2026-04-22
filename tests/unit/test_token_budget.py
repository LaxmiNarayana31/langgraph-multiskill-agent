import pytest
from langchain_core.messages import AIMessage, HumanMessage

from app.services.token_budget import TokenBudgetManager, count_tokens


def test_token_count() -> None:
    tokens = count_tokens("Hello world")
    assert tokens > 0


def test_history_trim_keeps_minimum() -> None:
    mgr = TokenBudgetManager(total_budget=500, response_reservation=100)
    history = [HumanMessage(content=f"message {i}") for i in range(20)]
    trimmed = mgr.trim_history(history, history_budget=50)
    assert len(trimmed) >= 1  # always returns something


def test_history_budget_never_negative() -> None:
    mgr = TokenBudgetManager(total_budget=100, response_reservation=200)
    budget = mgr.compute_history_budget(sp_tokens=50, skill_state_tokens=50)
    assert budget >= 0


def test_compression_threshold() -> None:
    mgr = TokenBudgetManager()
    short_history = [HumanMessage(content="hi")]
    assert not mgr.should_compress_history(short_history)


def test_trim_preserves_last_four() -> None:
    mgr = TokenBudgetManager(total_budget=10000, response_reservation=100)
    history = [HumanMessage(content=f"msg {i}") for i in range(10)]
    trimmed = mgr.trim_history(history, history_budget=10)
    # Even with tiny budget, last 4 are preserved
    assert len(trimmed) >= 4


def test_token_count_empty_string() -> None:
    assert count_tokens("") == 0
