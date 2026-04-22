from app.agent.skills.base import SkillDefinition
from app.agent.skills.code_reviewer import code_reviewer_skill
from app.agent.skills.research_analyst import research_analyst_skill
from app.agent.skills.sql_assistant import sql_assistant_skill
from app.agent.skills.writing_coach import writing_coach_skill


class SkillRegistry:
    """Central registry. Skills are loaded as data. This is NOT a router node."""

    def __init__(self) -> None:
        self._skills: dict[str, SkillDefinition] = {}
        self._register_defaults()

    def _register_defaults(self) -> None:
        for skill in [
            research_analyst_skill,
            writing_coach_skill,
            code_reviewer_skill,
            sql_assistant_skill,
        ]:
            self._skills[skill.skill_id] = skill

    def get(self, skill_id: str) -> SkillDefinition:
        if skill_id not in self._skills:
            raise KeyError(f"Skill '{skill_id}' not registered.")
        return self._skills[skill_id]

    def list_skills(self) -> list[SkillDefinition]:
        return list(self._skills.values())

    def skill_ids(self) -> list[str]:
        return list(self._skills.keys())

    def reload_from_config(self, config_path: str) -> None:
        """Hot-reload skills from a YAML/JSON config file (bonus feature)."""
        import json  # noqa: PLC0415

        with open(config_path) as f:
            if config_path.endswith(".json"):
                _data = json.load(f)
            else:
                try:
                    import yaml  # type: ignore[import-untyped]  # noqa: PLC0415

                    _data = yaml.safe_load(f)
                except ImportError:
                    raise RuntimeError("PyYAML not installed. Run: pip install pyyaml")
        # Dynamic skill registration from config would go here
        pass


skill_registry = SkillRegistry()
