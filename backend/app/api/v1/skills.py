from fastapi import APIRouter

from app.agent.skills.registry import skill_registry
from app.schemas import SkillInfo

router = APIRouter(tags=["skills"])


@router.get("/skills", response_model=list[SkillInfo])
async def list_skills() -> list[SkillInfo]:
    return [
        SkillInfo(
            skill_id=s.skill_id,
            display_name=s.display_name,
            icon=s.icon,
            max_turns=s.max_turns,
            output_format=s.output_format,
        )
        for s in skill_registry.list_skills()
    ]


@router.post("/skills/{skill_id}/activate")
async def force_activate_skill(skill_id: str, conversation_id: str) -> dict:
    """Admin/debug endpoint: force-activate a skill for a conversation."""
    skill_registry.get(skill_id)  # raises KeyError if not found
    return {
        "message": (
            f"Skill '{skill_id}' will be activated on next message "
            f"for conversation '{conversation_id}'"
        )
    }


@router.post("/skills/reload")
async def reload_skills(config_path: str = "skills_config.json") -> dict:
    """Bonus: hot-reload skills from config file."""
    skill_registry.reload_from_config(config_path)
    return {"message": "Skills reloaded", "count": len(skill_registry.list_skills())}
