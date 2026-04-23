"""
skill_session_service.py — helper functions for SkillSession DB operations.
Tracks per-skill session start/end, turn counts, and handoff summaries.
"""
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import SkillSession


async def open_skill_session(
    db: AsyncSession, conversation_id: str, skill_id: str
) -> SkillSession:
    """Create a new SkillSession record when a skill is activated."""
    session = SkillSession(
        id=str(uuid.uuid4()),
        conversation_id=conversation_id,
        skill_id=skill_id,
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return session


async def close_skill_session(
    db: AsyncSession,
    conversation_id: str,
    skill_id: str,
    final_state: dict | None = None,
    handoff_summary: str | None = None,
) -> None:
    """Mark the most-recent open session for a skill as ended."""
    from datetime import datetime, timezone  # noqa: PLC0415

    result = await db.execute(
        select(SkillSession)
        .where(
            SkillSession.conversation_id == conversation_id,
            SkillSession.skill_id == skill_id,
            SkillSession.ended_at.is_(None),
        )
        .order_by(SkillSession.started_at.desc())
        .limit(1)
    )
    sess = result.scalar_one_or_none()
    if sess:
        sess.ended_at = datetime.now(timezone.utc)
        sess.final_skill_state = final_state
        sess.handoff_summary = handoff_summary
        await db.commit()


async def increment_turn(
    db: AsyncSession, conversation_id: str, skill_id: str
) -> None:
    """Increment the turn counter on the active skill session."""
    result = await db.execute(
        select(SkillSession)
        .where(
            SkillSession.conversation_id == conversation_id,
            SkillSession.skill_id == skill_id,
            SkillSession.ended_at.is_(None),
        )
        .order_by(SkillSession.started_at.desc())
        .limit(1)
    )
    sess = result.scalar_one_or_none()
    if sess:
        sess.turn_count = (sess.turn_count or 0) + 1
        await db.commit()
