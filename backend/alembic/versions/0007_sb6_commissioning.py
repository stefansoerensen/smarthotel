"""sb6 commissioning of points

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-01 12:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "room_points",
        sa.Column("commissioning", sa.String(length=10), nullable=True),
        schema="smarthotel",
    )
    op.add_column(
        "room_points",
        sa.Column("commissioning_note", sa.String(length=300), nullable=True),
        schema="smarthotel",
    )
    op.add_column(
        "room_points",
        sa.Column("commissioned_at", sa.DateTime(timezone=True), nullable=True),
        schema="smarthotel",
    )
    op.add_column(
        "room_points",
        sa.Column("commissioned_by", sa.String(length=100), nullable=True),
        schema="smarthotel",
    )


def downgrade() -> None:
    for column in ("commissioned_by", "commissioned_at", "commissioning_note", "commissioning"):
        op.drop_column("room_points", column, schema="smarthotel")
