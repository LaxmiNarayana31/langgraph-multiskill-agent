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
