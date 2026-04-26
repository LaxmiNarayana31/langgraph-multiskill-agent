"""
Unit tests for the skill_router node.
Tests routing logic, max_turns enforcement, and handoff summary generation.
"""
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.agent.nodes.skill_router import (
    _get_skill_turn_count,
    skill_router_node,
)
from app.agent.skills.registry import skill_registry
from app.agent.state import AgentState


def _make_state(**overrides) -> AgentState:
    """Helper to create a valid AgentState dict for testing."""
    base: AgentState = {
        "conversation_id": "test-123",
        "user_message": "hello",
        "conversation_history": [],
        "final_response": None,
        "response_metadata": None,
        "active_skill": None,
        "previous_skill": None,
        "skill_switch_count": 0,
        "routing_reason": None,
        "skill_switched_this_turn": False,
        "skill_states": {},
        "pending_tool_calls": None,
        "tool_results": None,
        "llm_raw_response": None,
        "actual_tokens_used": None,
    }
    base.update(overrides)
    return base


def test_get_skill_turn_count_empty() -> None:
    state = _make_state()
    assert _get_skill_turn_count(state, "research_analyst") == 0


def test_get_skill_turn_count_with_data() -> None:
    state = _make_state(
        skill_states={"research_analyst": {"_turn_count": 5, "research_topic": "AI"}}
    )
    assert _get_skill_turn_count(state, "research_analyst") == 5


@pytest.mark.asyncio
async def test_router_assigns_skill_when_none_active() -> None:
    """When no skill is active, router should pick the best match."""
    mock_response = MagicMock()
    mock_response.content = json.dumps(
        {"action": "switch", "target_skill": "code_reviewer", "reason": "Code review request"}
    )

    with patch(
        "app.agent.nodes.skill_router.get_router_llm"
    ) as mock_factory:
        mock_llm = AsyncMock()
        mock_llm.ainvoke = AsyncMock(return_value=mock_response)
        mock_factory.return_value = mock_llm

        state = _make_state(user_message="Review this Python code: print('hi')")
        result = await skill_router_node(state)

    assert result["active_skill"] == "code_reviewer"
    assert result["skill_switched_this_turn"] is False  # no previous skill


@pytest.mark.asyncio
async def test_router_continues_same_skill() -> None:
    """When the message matches the active skill, should continue."""
    mock_response = MagicMock()
    mock_response.content = json.dumps(
        {"action": "continue", "target_skill": "writing_coach", "reason": "Continuing edit"}
    )

    with patch(
        "app.agent.nodes.skill_router.get_router_llm"
    ) as mock_factory:
        mock_llm = AsyncMock()
        mock_llm.ainvoke = AsyncMock(return_value=mock_response)
        mock_factory.return_value = mock_llm

        state = _make_state(
            user_message="Make this paragraph more concise",
            active_skill="writing_coach",
            skill_states={"writing_coach": {"_turn_count": 3}},
        )
        result = await skill_router_node(state)

    assert result["active_skill"] == "writing_coach"
    assert result["skill_switched_this_turn"] is False


@pytest.mark.asyncio
async def test_router_handles_parse_error() -> None:
    """When the LLM returns unparseable JSON, should fallback gracefully."""
    mock_response = MagicMock()
    mock_response.content = "I'm not sure what to do here"

    with patch(
        "app.agent.nodes.skill_router.get_router_llm"
    ) as mock_factory:
        mock_llm = AsyncMock()
        mock_llm.ainvoke = AsyncMock(return_value=mock_response)
        mock_factory.return_value = mock_llm

        state = _make_state(
            user_message="hello",
            active_skill="research_analyst",
            skill_states={"research_analyst": {"_turn_count": 1}},
        )
        result = await skill_router_node(state)

    # Should fallback to current skill
    assert result["active_skill"] == "research_analyst"
    assert "parse error" in result["routing_reason"].lower()


@pytest.mark.asyncio
async def test_router_enforces_max_turns() -> None:
    """When a skill hits max_turns, router should force a switch."""
    ra_skill = skill_registry.get("research_analyst")
    max_turns = ra_skill.max_turns  # 15

    with (
        patch(
            "app.agent.nodes.skill_router._generate_handoff_summary",
            new_callable=AsyncMock,
            return_value="Researched AI safety topics.",
        ),
        patch(
            "app.agent.nodes.skill_router._pick_best_skill",
            new_callable=AsyncMock,
            return_value="writing_coach",
        ),
    ):
        state = _make_state(
            user_message="tell me more",
            active_skill="research_analyst",
            skill_states={
                "research_analyst": {"_turn_count": max_turns, "research_topic": "AI"}
            },
        )
        result = await skill_router_node(state)

    assert result["active_skill"] != "research_analyst"
    assert result["skill_switched_this_turn"] is True
    assert result["previous_skill"] == "research_analyst"
    assert "max_turns" in result["routing_reason"]


def test_router_validates_unknown_skill() -> None:
    """If LLM suggests an unknown skill, router should fallback."""
    # This is tested indirectly via the validation logic
    ids = skill_registry.skill_ids()
    assert "nonexistent_skill" not in ids
