import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.config import Base
from app.models.conversation import Conversation


class SkillSession(Base):
    __tablename__ = "skill_sessions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.conversation_id"))
    skill_id: Mapped[str] = mapped_column(String)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    turn_count: Mapped[int] = mapped_column(Integer, default=0)
    final_skill_state: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    handoff_summary: Mapped[str | None] = mapped_column(String, nullable=True)

    # Relationships with Conversation
    conversation: Mapped["Conversation"] = relationship(back_populates="skill_sessions")
