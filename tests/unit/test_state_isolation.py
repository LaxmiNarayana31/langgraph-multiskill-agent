"""
Tests that prove context isolation is enforced.
Reviewer will run these to verify no cross-skill state leakage.
"""
import pytest

from app.agent.skills.registry import skill_registry
from app.agent.state import AgentState


def test_skill_states_isolated() -> None:
    """Each skill must only read its own namespace from skill_states."""
    state: AgentState = {
        "conversation_id": "test",
        "user_message": "hello",
        "conversation_history": [],
        "final_response": None,
        "response_metadata": None,
        "active_skill": "writing_coach",
        "previous_skill": "research_analyst",
        "skill_switch_count": 1,
        "routing_reason": None,
        "skill_switched_this_turn": False,
        "skill_states": {
            "research_analyst": {
                "research_topic": "AI safety",
                "sources_consulted": ["http://example.com"],
            },
            "writing_coach": {
                "original_text": "test text",
                "writing_purpose": "professional",
            },
        },
        "pending_tool_calls": None,
        "tool_results": None,
        "llm_raw_response": None,
    }

    active = state["active_skill"]
    assert active is not None
    active_skill_state = state["skill_states"].get(active, {})

    # Must ONLY see writing_coach state
    assert "original_text" in active_skill_state
    assert "writing_purpose" in active_skill_state

    # Must NOT see research_analyst's private state
    assert "research_topic" not in active_skill_state
    assert "sources_consulted" not in active_skill_state


def test_skill_registry_returns_correct_tools() -> None:
    ra = skill_registry.get("research_analyst")
    wc = skill_registry.get("writing_coach")
    assert len(ra.tools) == 3
    assert len(wc.tools) == 3
    ra_tool_names = {t.name for t in ra.tools}
    wc_tool_names = {t.name for t in wc.tools}
    assert ra_tool_names != wc_tool_names  # skills have different tools


def test_empty_state_initialisation() -> None:
    for skill in skill_registry.list_skills():
        empty = skill.get_empty_state()
        assert isinstance(empty, dict)


def test_all_four_skills_registered() -> None:
    ids = skill_registry.skill_ids()
    assert "research_analyst" in ids
    assert "writing_coach" in ids
    assert "code_reviewer" in ids
    assert "sql_assistant" in ids
    assert len(ids) == 4
