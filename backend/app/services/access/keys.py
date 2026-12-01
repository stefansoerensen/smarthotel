"""Room keys: the Hotel OS decides who may enter, Smart Building issues the key (hub d45).

The Hotel OS (its key reconciliation) calls with reservation, room, holder and validity. The
same request again returns the same key, so its retries are harmless. Revoking clears holder and
PIN; the row stays for the record.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import DomainError, NotFoundError
from app.models.access.access_key import AccessKey
from app.services.access.locks import lock_system
from app.services.platform import events
from app.services.twin import rooms

if TYPE_CHECKING:
    from app.models.estate.property import Property


async def issue(
    session: AsyncSession,
    prop: Property,
    *,
    reservation_code: str,
    room_code: str,
    holder: str,
    valid_from: datetime,
    valid_until: datetime,
) -> tuple[AccessKey, bool]:
    """Issue a key; returns it and whether it is new."""
    if valid_until <= valid_from:
        raise DomainError("access.window", "valid_until must be after valid_from")
    room = await rooms.find_room(session, prop, room_code)
    if room is None:
        raise DomainError("access.unknown_room", f"Room '{room_code}' is not known in {prop.code}")
    result = await session.execute(
        select(AccessKey).where(
            AccessKey.property_id == prop.id,
            AccessKey.room_id == room.id,
            AccessKey.reservation_code == reservation_code,
            AccessKey.valid_until == valid_until,
            AccessKey.status == "active",
        )
    )
    existing = result.scalars().first()
    if existing is not None:
        return existing, False
    system = lock_system()
    issued = await system.issue(room_code=room.code, valid_from=valid_from, valid_until=valid_until)
    key = AccessKey(
        property_id=prop.id,
        room_id=room.id,
        reservation_code=reservation_code,
        holder=holder,
        valid_from=valid_from,
        valid_until=valid_until,
        pin=issued.pin,
        lock_system=system.name,
        remote_id=issued.remote_id,
        status="active",
    )
    session.add(key)
    await session.flush()
    await events.emit(
        session,
        topic="access",
        event_type="key_issued",
        entity_code=f"{prop.code}/{room.code}",
        property_code=prop.code,
        payload={
            "unit_name": room.code,
            "reservation_code": reservation_code,
            "valid_from": valid_from.isoformat(),
            "valid_until": valid_until.isoformat(),
        },
    )
    return key, True


async def get_key(session: AsyncSession, key_id: uuid.UUID) -> AccessKey:
    """Load a key."""
    key = await session.get(AccessKey, key_id)
    if key is None:
        raise NotFoundError("access_key", key_id)
    return key


async def revoke(
    session: AsyncSession, prop: Property, key_id: uuid.UUID, *, now: datetime
) -> None:
    """Withdraw an active key of ``prop``; unknown or already revoked keys are NotFound."""
    key = await session.get(AccessKey, key_id)
    if key is None or key.property_id != prop.id or key.status != "active":
        raise NotFoundError("access_key", key_id)
    if key.remote_id:
        await lock_system().revoke(key.remote_id)
    key.status = "revoked"
    key.revoked_at = now
    key.holder = None
    key.pin = None
    room_code = (await rooms.room_codes_of(session, {key.room_id})).get(key.room_id, "")
    await session.flush()
    await events.emit(
        session,
        topic="access",
        event_type="key_revoked",
        entity_code=f"{prop.code}/{room_code}",
        property_code=prop.code,
        payload={"unit_name": room_code, "reservation_code": key.reservation_code},
    )


async def list_keys(
    session: AsyncSession, prop: Property, *, include_revoked: bool = False
) -> list[tuple[AccessKey, str]]:
    """Keys of ``prop`` with their room codes, newest first."""
    stmt = select(AccessKey).where(AccessKey.property_id == prop.id)
    if not include_revoked:
        stmt = stmt.where(AccessKey.status == "active")
    found = list((await session.execute(stmt.order_by(AccessKey.created_at.desc()))).scalars())
    codes = await rooms.room_codes_of(session, {k.room_id for k in found})
    return [(k, codes.get(k.room_id, "")) for k in found]
