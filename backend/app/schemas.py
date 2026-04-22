from typing import Optional

from pydantic import BaseModel


class ChatRequest(BaseModel):
    conversation_id: Optional[str] = None
    message: str
    force_skill: Optional[str] = None


class ChatResponse(BaseModel):
    conversation_id: str
    response: str
    active_skill: str
    skill_switched: bool
    previous_skill: Optional[str]
    tokens_used: int
    output_format: str


class SkillInfo(BaseModel):
    skill_id: str
    display_name: str
    icon: str
    max_turns: int
    output_format: str


class ConversationMeta(BaseModel):
    conversation_id: str
    total_turns: int
    active_skill: Optional[str]
    skill_switch_count: int
    token_usage_total: int


class SkillSessionInfo(BaseModel):
    skill_id: str
    started_at: str
    ended_at: Optional[str]
    turn_count: int
    handoff_summary: Optional[str]
