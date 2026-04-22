from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Conversation, SkillSession
from app.schemas import ConversationMeta, SkillSessionInfo

router = APIRouter(tags=["conversations"])


@router.get("/conversations/{conversation_id}", response_model=ConversationMeta)
async def get_conversation(
    conversation_id: str, db: AsyncSession = Depends(get_db)
) -> ConversationMeta:
    result = await db.execute(
        select(Conversation).where(Conversation.conversation_id == conversation_id)
    )
    convo = result.scalar_one_or_none()
    if not convo:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return ConversationMeta(
        conversation_id=convo.conversation_id,
        total_turns=convo.total_turns or 0,
        active_skill=convo.active_skill,
        skill_switch_count=len(convo.skill_switch_history or []),
        token_usage_total=convo.token_usage_total or 0,
    )


@router.get(
    "/conversations/{conversation_id}/skill-sessions",
    response_model=list[SkillSessionInfo],
)
async def get_skill_sessions(
    conversation_id: str, db: AsyncSession = Depends(get_db)
) -> list[SkillSessionInfo]:
    result = await db.execute(
        select(SkillSession).where(SkillSession.conversation_id == conversation_id)
    )
    sessions = result.scalars().all()
    return [
        SkillSessionInfo(
            skill_id=s.skill_id,
            started_at=str(s.started_at),
            ended_at=str(s.ended_at) if s.ended_at else None,
            turn_count=s.turn_count,
            handoff_summary=s.handoff_summary,
        )
        for s in sessions
    ]
