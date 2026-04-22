import pytest

from app.agent.skills.base import SkillDefinition
from app.agent.skills.registry import SkillRegistry, skill_registry


def test_registry_has_four_skills() -> None:
    assert len(skill_registry.list_skills()) == 4


def test_registry_get_known_skill() -> None:
    skill = skill_registry.get("research_analyst")
    assert skill.skill_id == "research_analyst"
    assert skill.display_name == "Research Analyst"
    assert skill.icon == "🔬"


def test_registry_get_unknown_raises() -> None:
    with pytest.raises(KeyError):
        skill_registry.get("nonexistent_skill")


def test_skill_ids_complete() -> None:
    ids = set(skill_registry.skill_ids())
    assert ids == {"research_analyst", "writing_coach", "code_reviewer", "sql_assistant"}


def test_each_skill_has_tools() -> None:
    for skill in skill_registry.list_skills():
        assert len(skill.tools) > 0, f"{skill.skill_id} has no tools"


def test_each_skill_has_system_prompt() -> None:
    for skill in skill_registry.list_skills():
        assert len(skill.system_prompt) > 50, f"{skill.skill_id} system prompt too short"


def test_each_skill_has_private_state() -> None:
    for skill in skill_registry.list_skills():
        assert isinstance(skill.private_state_schema, dict)
        assert len(skill.private_state_schema) > 0


def test_get_empty_state_returns_copy() -> None:
    skill = skill_registry.get("research_analyst")
    state1 = skill.get_empty_state()
    state2 = skill.get_empty_state()
    # Modifying one should not affect the other
    state1["research_topic"] = "mutated"
    assert state2["research_topic"] is None
