
"""add pending agent state to conversations

Revision ID: b75a6d530102
Revises: 733b7d27547a
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "b75a6d530102"
down_revision = "733b7d27547a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "conversations",
        sa.Column(
            "pending_agent_state",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
    )


def downgrade() -> None:
    op.drop_column("conversations", "pending_agent_state")
