import uuid
from datetime import datetime

from sqlalchemy import DateTime, Integer, JSON, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.config import Base
from app.models.skill_session import SkillSession


class Conversation(Base):
    __tablename__ = "conversations"

    conversation_id: Mapped[str] = mapped_column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_active: Mapped[datetime] = mapped_column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())
    active_skill: Mapped[str | None] = mapped_column(String, nullable=True)
    total_turns: Mapped[int] = mapped_column(Integer, default=0)
    skill_switch_history: Mapped[list] = mapped_column(JSON, default=list)
    token_usage_total: Mapped[int] = mapped_column(Integer, default=0)

    # Relationships with SkillSession
    skill_sessions: Mapped[list["SkillSession"]] = relationship(back_populates="conversation")
