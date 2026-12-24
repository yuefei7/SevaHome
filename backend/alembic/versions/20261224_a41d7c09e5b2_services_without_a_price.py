"""services without a price

Revision ID: a41d7c09e5b2
Revises: c86fb6af37ab
Create Date: 2026-12-24 17:55:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a41d7c09e5b2"
down_revision: str | Sequence[str] | None = "c86fb6af37ab"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.alter_column(
        "provider_services", "hourly_rate_paisa", existing_type=sa.Integer(), nullable=True
    )


def downgrade() -> None:
    """Downgrade schema. Jobs that have no price yet cannot be kept."""
    op.execute("DELETE FROM provider_services WHERE hourly_rate_paisa IS NULL")
    op.alter_column(
        "provider_services", "hourly_rate_paisa", existing_type=sa.Integer(), nullable=False
    )
