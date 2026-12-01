"""sb6 room observations

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-01 11:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "rooms", sa.Column("sensed", sa.String(length=20), nullable=True), schema="smarthotel"
    )
    op.add_column(
        "rooms",
        sa.Column("sensed_since", sa.DateTime(timezone=True), nullable=True),
        schema="smarthotel",
    )
    op.add_column(
        "rooms",
        sa.Column("presence_seen_at", sa.DateTime(timezone=True), nullable=True),
        schema="smarthotel",
    )
    op.add_column(
        "rooms",
        sa.Column("status_proposal", sa.String(length=30), nullable=True),
        schema="smarthotel",
    )
    op.add_column(
        "rooms",
        sa.Column(
            "alarms",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        schema="smarthotel",
    )


def downgrade() -> None:
    for column in ("alarms", "status_proposal", "presence_seen_at", "sensed_since", "sensed"):
        op.drop_column("rooms", column, schema="smarthotel")
