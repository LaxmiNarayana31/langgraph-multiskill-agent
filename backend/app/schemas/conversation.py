from typing import Optional

from pydantic import BaseModel


class ConversationMeta(BaseModel):
    conversation_id: str
    total_turns: int
    active_skill: Optional[str]
    skill_switch_count: int
    token_usage_total: int


class SkillSessionInfo(BaseModel):
    skill_id: str
    started_at: str
    ended_at: Optional[str] = None
    turn_count: int
    handoff_summary: Optional[str] = None
