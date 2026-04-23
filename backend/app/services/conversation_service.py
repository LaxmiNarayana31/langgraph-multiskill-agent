"""
conversation_service.py — helper functions for Conversation DB operations.
Used by the chat API to upsert and update conversation records.
"""
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Conversation


async def get_or_create_conversation(
    db: AsyncSession, conversation_id: str | None = None
) -> Conversation:
    """Return existing conversation or create a new one."""
    cid = conversation_id or str(uuid.uuid4())
    result = await db.execute(
        select(Conversation).where(Conversation.conversation_id == cid)
    )
    convo = result.scalar_one_or_none()
    if not convo:
        convo = Conversation(conversation_id=cid)
        db.add(convo)
        await db.commit()
        await db.refresh(convo)
    return convo


async def record_turn(
    db: AsyncSession,
    convo: Conversation,
    skill_id: str,
    tokens_used: int,
    skill_switched: bool,
    previous_skill: str | None,
) -> None:
    """Increment turn counter and update skill/token metadata."""
    convo.total_turns = (convo.total_turns or 0) + 1
    convo.active_skill = skill_id
    convo.token_usage_total = (convo.token_usage_total or 0) + tokens_used
    if skill_switched:
        convo.skill_switch_history = (convo.skill_switch_history or []) + [
            {
                "from": previous_skill,
                "to": skill_id,
                "turn": convo.total_turns,
            }
        ]
    await db.commit()
