from pydantic import BaseModel


class SkillInfo(BaseModel):
    skill_id: str
    display_name: str
    icon: str
    max_turns: int
    output_format: str
