"""esewa payments

Revision ID: 5d0e7b9a3c14
Revises: 51cf888bf95c
Create Date: 2026-12-25 18:50:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "5d0e7b9a3c14"
down_revision: str | Sequence[str] | None = "51cf888bf95c"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _allow_methods(*methods: str) -> None:
    """Alembic does not notice a new value in a checked enum, so this is by hand."""
    op.drop_constraint(op.f("ck_payments_method"), "payments", type_="check")
    op.create_check_constraint(
        op.f("ck_payments_method"), "payments", sa.column("method").in_(methods)
    )


def upgrade() -> None:
    """Upgrade schema."""
    _allow_methods("cash", "test", "esewa")


def downgrade() -> None:
    """Downgrade schema."""
    # Older code knows only the other pretend payment, which also moves no money.
    op.execute("UPDATE payments SET method = 'test' WHERE method = 'esewa'")
    _allow_methods("cash", "test")
