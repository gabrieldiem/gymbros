"""add weekly events

Revision ID: a8c2e4f6b1d3
Revises: f6b3d0a48c91
"""

import sqlalchemy as sa
from alembic import op

revision = "a8c2e4f6b1d3"
down_revision = "f6b3d0a48c91"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """A new table, so the previous version keeps working on a rollback (it never reads it)."""
    op.create_table(
        "weekly_events",
        sa.Column(
            "crew_id", sa.Uuid(), sa.ForeignKey("crews.id", ondelete="CASCADE"), primary_key=True
        ),
        sa.Column("week_start", sa.Date(), primary_key=True),
        sa.Column("event_id", sa.String(40), nullable=False),
    )


def downgrade() -> None:
    """Drop the table. The rotation's schedule gives the same events back for weeks it stored."""
    op.drop_table("weekly_events")
