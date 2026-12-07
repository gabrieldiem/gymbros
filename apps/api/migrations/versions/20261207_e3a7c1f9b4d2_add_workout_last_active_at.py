"""add workouts.last_active_at

Revision ID: e3a7c1f9b4d2
Revises: d8f1b3c6e2a9
"""

import sqlalchemy as sa
from alembic import op

revision = "e3a7c1f9b4d2"
down_revision = "d8f1b3c6e2a9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """A nullable column, so the previous version keeps working on a rollback (it never reads it,
    and rows it writes leave it null, which falls back to started_at)."""
    op.add_column(
        "workouts", sa.Column("last_active_at", sa.DateTime(timezone=True), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("workouts", "last_active_at")
