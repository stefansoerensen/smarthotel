"""Room keys: the Hotel OS issues and withdraws them, the property's team sees them (SB7)."""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Header, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_clock, get_db, get_scoped_property
from app.api.native.hotel_os import _matches
from app.core.clock import Clock
from app.core.config import settings
from app.core.errors import NotFoundError
from app.models.estate.property import Property
from app.models.integration.hotel_os_link import HotelOsLink
from app.services.access import keys

router = APIRouter(tags=["access"])


class KeyIn(BaseModel):
    """A key the Hotel OS wants (the lock API its key reconciliation speaks)."""

    reservation: str = Field(min_length=1, max_length=60)
    room: str = Field(min_length=1, max_length=20)
    holder: str = Field(default="", max_length=200)
    valid_from: datetime
    valid_until: datetime


class KeyCreatedOut(BaseModel):
    """The lock system's id for the key and the PIN for code locks."""

    id: str
    pin: str | None


class AccessKeyOut(BaseModel):
    """A key as the property's team sees it: no holder, no PIN."""

    id: str
    room_code: str
    reservation_code: str
    valid_from: datetime
    valid_until: datetime
    lock_system: str
    status: str
    revoked_at: datetime | None


class AccessKeysOut(BaseModel):
    """Keys of a property."""

    items: list[AccessKeyOut]
    total: int


def _check_bearer(authorization: str) -> None:
    token = authorization.removeprefix("Bearer ").strip() if authorization else ""
    if not _matches(token, settings.hotel_os_inbox_key):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid key")


async def _property_of(db: AsyncSession, hotel_os_code: str) -> Property:
    result = await db.execute(
        select(HotelOsLink).where(HotelOsLink.hotel_os_property_code == hotel_os_code)
    )
    link = result.scalars().first()
    prop = await db.get(Property, link.property_id) if link is not None else None
    if prop is None:
        raise NotFoundError("hotel_os_link", hotel_os_code)
    return prop


@router.post("/integrations/hotel-os/access/{hotel_os_code}/api/v1/keys")
async def issue_key(
    hotel_os_code: str,
    data: KeyIn,
    response: Response,
    authorization: str = Header(""),
    db: AsyncSession = Depends(get_db),
) -> KeyCreatedOut:
    """Issue a key (201); the same request again returns the same key (200)."""
    _check_bearer(authorization)
    prop = await _property_of(db, hotel_os_code)
    key, created = await keys.issue(
        db,
        prop,
        reservation_code=data.reservation,
        room_code=data.room,
        holder=data.holder,
        valid_from=data.valid_from,
        valid_until=data.valid_until,
    )
    out = KeyCreatedOut(id=str(key.id), pin=key.pin)
    await db.commit()
    response.status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
    return out


@router.delete(
    "/integrations/hotel-os/access/{hotel_os_code}/api/v1/keys/{key_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def revoke_key(
    hotel_os_code: str,
    key_id: uuid.UUID,
    authorization: str = Header(""),
    db: AsyncSession = Depends(get_db),
    clock: Clock = Depends(get_clock),
) -> Response:
    """Withdraw a key; an unknown or already withdrawn key answers 404."""
    _check_bearer(authorization)
    prop = await _property_of(db, hotel_os_code)
    await keys.revoke(db, prop, key_id, now=clock.now())
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/properties/{property_code}/access-keys", response_model=AccessKeysOut)
async def list_access_keys(
    include_revoked: bool = False,
    prop: Property = Depends(get_scoped_property),
    db: AsyncSession = Depends(get_db),
) -> AccessKeysOut:
    """Keys of the property, newest first."""
    found = await keys.list_keys(db, prop, include_revoked=include_revoked)
    items = [
        AccessKeyOut(
            id=str(k.id),
            room_code=code,
            reservation_code=k.reservation_code,
            valid_from=k.valid_from,
            valid_until=k.valid_until,
            lock_system=k.lock_system,
            status=k.status,
            revoked_at=k.revoked_at,
        )
        for k, code in found
    ]
    return AccessKeysOut(items=items, total=len(items))
