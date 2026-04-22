"""Initial tables: conversations and skill_sessions

Revision ID: 001
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "conversations",
        sa.Column("conversation_id", sa.String(), primary_key=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
        ),
        sa.Column(
            "last_active",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            onupdate=sa.func.now(),
        ),
        sa.Column("active_skill", sa.String(), nullable=True),
        sa.Column("total_turns", sa.Integer(), default=0),
        sa.Column("skill_switch_history", JSONB(), default=list),
        sa.Column("token_usage_total", sa.Integer(), default=0),
    )
    op.create_table(
        "skill_sessions",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column(
            "conversation_id",
            sa.String(),
            sa.ForeignKey("conversations.conversation_id"),
        ),
        sa.Column("skill_id", sa.String()),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
        ),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("turn_count", sa.Integer(), default=0),
        sa.Column("final_skill_state", JSONB(), nullable=True),
        sa.Column("handoff_summary", sa.String(), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("skill_sessions")
    op.drop_table("conversations")
