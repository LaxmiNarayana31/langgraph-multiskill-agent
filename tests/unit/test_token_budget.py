"""
Unit tests for the token budget manager.
Tests token counting, history trimming, budget calculation, and compression.
"""
import pytest
from langchain_core.messages import AIMessage, HumanMessage

from app.services.token_budget import TokenBudgetManager, count_tokens


def test_token_count() -> None:
    tokens = count_tokens("Hello world")
    assert tokens > 0


def test_token_count_empty_string() -> None:
    assert count_tokens("") == 0


def test_history_trim_keeps_minimum() -> None:
    mgr = TokenBudgetManager(total_budget=500, response_reservation=100)
    history = [HumanMessage(content=f"message {i}") for i in range(20)]
    trimmed = mgr.trim_history(history, history_budget=50)
    assert len(trimmed) >= 4  # always preserves last 4 messages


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


def test_compress_history_splits_correctly() -> None:
    mgr = TokenBudgetManager()
    history = [
        HumanMessage(content=f"user msg {i}") for i in range(10)
    ]
    compressed = mgr.compress_history(history)
    # Should have 1 summary + 5 recent messages = 6
    assert len(compressed) == 6
    assert "COMPRESSED HISTORY" in str(compressed[0].content)


def test_compress_history_short_list() -> None:
    mgr = TokenBudgetManager()
    history = [HumanMessage(content="only one")]
    compressed = mgr.compress_history(history)
    assert len(compressed) == 1  # too short to compress


def test_compute_history_budget() -> None:
    mgr = TokenBudgetManager(total_budget=16000, response_reservation=2000)
    budget = mgr.compute_history_budget(sp_tokens=1000, skill_state_tokens=500)
    assert budget == 12500  # 16000 - 1000 - 500 - 2000


def test_trim_without_budget_uses_max_turns() -> None:
    mgr = TokenBudgetManager()
    history = [HumanMessage(content=f"msg {i}") for i in range(100)]
    trimmed = mgr.trim_history(history)  # no history_budget → uses max_turns
    # Default MAX_HISTORY_TURNS=20 → max 40 messages
    assert len(trimmed) <= 40
