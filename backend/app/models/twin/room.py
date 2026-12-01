"""Rooms and their twin points."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, TimestampMixin, fk


class Room(TimestampMixin, Base):
    """A room of a property and its digital twin."""

    __tablename__ = "rooms"
    __table_args__ = (UniqueConstraint("property_id", "code"),)

    property_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey(fk("properties")), nullable=False, index=True
    )
    room_type_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey(fk("room_types")), nullable=True, index=True
    )
    code: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    floor: Mapped[str | None] = mapped_column(String(20), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    # From the Hotel OS (ADR-0007): vacant, arriving or occupied; mode eco, preheat or comfort.
    occupancy: Mapped[str | None] = mapped_column(String(20), nullable=True)
    mode: Mapped[str | None] = mapped_column(String(20), nullable=True)
    mode_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reservation_code: Mapped[str | None] = mapped_column(String(60), nullable=True)
    # What the sensors see (SB6): present or absent, a proposal for the Hotel OS, open alarms.
    sensed: Mapped[str | None] = mapped_column(String(20), nullable=True)
    sensed_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    presence_seen_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    status_proposal: Mapped[str | None] = mapped_column(String(30), nullable=True)
    alarms: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )


class RoomPoint(TimestampMixin, Base):
    """One data point of a room: its last known value, when and from where it came."""

    __tablename__ = "room_points"
    __table_args__ = (UniqueConstraint("room_id", "key"),)

    room_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey(fk("rooms")), nullable=False, index=True
    )
    device_id: Mapped[uuid.UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey(fk("devices")), nullable=True, index=True
    )
    key: Mapped[str] = mapped_column(String(40), nullable=False)
    label: Mapped[str] = mapped_column(String(100), nullable=False)
    kind: Mapped[str] = mapped_column(String(30), nullable=False)
    unit: Mapped[str | None] = mapped_column(String(20), nullable=True)
    writable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    value: Mapped[float | None] = mapped_column(Float, nullable=True)
    value_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    source: Mapped[str | None] = mapped_column(String(20), nullable=True)
    # A value written for a point behind a gateway, until the gateway reports it (ADR-0006).
    desired: Mapped[float | None] = mapped_column(Float, nullable=True)
    desired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Point-to-point test at commissioning (SB6, HT-246): passed or failed, by whom, when.
    commissioning: Mapped[str | None] = mapped_column(String(10), nullable=True)
    commissioning_note: Mapped[str | None] = mapped_column(String(300), nullable=True)
    commissioned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    commissioned_by: Mapped[str | None] = mapped_column(String(100), nullable=True)
