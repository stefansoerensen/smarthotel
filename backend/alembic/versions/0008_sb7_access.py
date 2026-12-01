"""sb7 access keys

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-01 14:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "access_keys",
        sa.Column("property_id", sa.UUID(), nullable=False),
        sa.Column("room_id", sa.UUID(), nullable=False),
        sa.Column("reservation_code", sa.String(length=60), nullable=False),
        sa.Column("holder", sa.String(length=200), nullable=True),
        sa.Column("valid_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("valid_until", sa.DateTime(timezone=True), nullable=False),
        sa.Column("pin", sa.String(length=12), nullable=True),
        sa.Column("lock_system", sa.String(length=30), nullable=False),
        sa.Column("remote_id", sa.String(length=100), nullable=True),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["property_id"],
            ["smarthotel.properties.id"],
            name=op.f("fk_access_keys_property_id_properties"),
        ),
        sa.ForeignKeyConstraint(
            ["room_id"], ["smarthotel.rooms.id"], name=op.f("fk_access_keys_room_id_rooms")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_access_keys")),
        schema="smarthotel",
    )
    op.create_index(
        "ix_access_keys_property_status",
        "access_keys",
        ["property_id", "status"],
        unique=False,
        schema="smarthotel",
    )
    op.create_index(
        op.f("ix_access_keys_room_id"),
        "access_keys",
        ["room_id"],
        unique=False,
        schema="smarthotel",
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_access_keys_room_id"), table_name="access_keys", schema="smarthotel")
    op.drop_index("ix_access_keys_property_status", table_name="access_keys", schema="smarthotel")
    op.drop_table("access_keys", schema="smarthotel")
