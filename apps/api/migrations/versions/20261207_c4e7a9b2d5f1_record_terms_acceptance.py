"""record terms acceptance

Revision ID: c4e7a9b2d5f1
Revises: a8c2e4f6b1d3
"""

import sqlalchemy as sa
from alembic import op

revision = "c4e7a9b2d5f1"
down_revision = "a8c2e4f6b1d3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Nullable columns, so the previous version keeps working on a rollback (it never reads
    them). Everyone starts with no acceptance and is asked once."""
    op.add_column("users", sa.Column("terms_accepted_version", sa.String(20), nullable=True))
    op.add_column(
        "users", sa.Column("terms_accepted_at", sa.DateTime(timezone=True), nullable=True)
    )


def downgrade() -> None:
    """Drop the record of who accepted what."""
    op.drop_column("users", "terms_accepted_at")
    op.drop_column("users", "terms_accepted_version")
