import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Conversation(Base):
    __tablename__ = "conversations"

    conversation_id: Mapped[str] = mapped_column(
        String, primary_key=True, default=lambda: str(uuid.uuid4())
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    last_active: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), onupdate=func.now(), server_default=func.now()
    )
    active_skill: Mapped[str | None] = mapped_column(String, nullable=True)
    total_turns: Mapped[int] = mapped_column(Integer, default=0)
    skill_switch_history: Mapped[list] = mapped_column(JSON, default=list)
    token_usage_total: Mapped[int] = mapped_column(Integer, default=0)

    skill_sessions: Mapped[list["SkillSession"]] = relationship(
        back_populates="conversation"
    )


class SkillSession(Base):
    __tablename__ = "skill_sessions"

    id: Mapped[str] = mapped_column(
        String, primary_key=True, default=lambda: str(uuid.uuid4())
    )
    conversation_id: Mapped[str] = mapped_column(
        ForeignKey("conversations.conversation_id")
    )
    skill_id: Mapped[str] = mapped_column(String)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    turn_count: Mapped[int] = mapped_column(Integer, default=0)
    final_skill_state: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    handoff_summary: Mapped[str | None] = mapped_column(String, nullable=True)

    conversation: Mapped["Conversation"] = relationship(back_populates="skill_sessions")
