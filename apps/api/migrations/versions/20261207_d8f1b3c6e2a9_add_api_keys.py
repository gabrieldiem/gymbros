"""add api keys

Revision ID: d8f1b3c6e2a9
Revises: c4e7a9b2d5f1
"""

import sqlalchemy as sa
from alembic import op

revision = "d8f1b3c6e2a9"
down_revision = "c4e7a9b2d5f1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """A new table, so the previous version keeps working on a rollback (it never reads it,
    and keys simply stop working until this version is back)."""
    op.create_table(
        "api_keys",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("name", sa.String(40), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("hint", sa.String(8), nullable=False),
        sa.Column("can_write", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    """Drop the table: every key stops working."""
    op.drop_table("api_keys")
