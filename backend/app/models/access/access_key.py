"""Room keys the Hotel OS has issued through Smart Building (SB7, hub d45)."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TimestampMixin, fk


class AccessKey(TimestampMixin, Base):
    """One key for one room and one stay.

    The holder's name and the PIN are kept only while the key is active; revoking clears both.
    """

    __tablename__ = "access_keys"
    __table_args__ = (Index("ix_access_keys_property_status", "property_id", "status"),)

    property_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey(fk("properties")), nullable=False
    )
    room_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey(fk("rooms")), nullable=False, index=True
    )
    reservation_code: Mapped[str] = mapped_column(String(60), nullable=False)
    holder: Mapped[str | None] = mapped_column(String(200), nullable=True)
    valid_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    valid_until: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    pin: Mapped[str | None] = mapped_column(String(12), nullable=True)
    lock_system: Mapped[str] = mapped_column(String(30), nullable=False)
    remote_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="active")
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
