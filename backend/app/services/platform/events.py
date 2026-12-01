"""Emit domain events into the transactional outbox."""

import logging
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import and_, or_, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import utcnow
from app.core.errors import DomainError
from app.models.platform.outbox_event import OutboxEvent

logger = logging.getLogger(__name__)


async def emit(
    session: AsyncSession,
    *,
    topic: str,
    event_type: str,
    entity_code: str,
    property_code: str | None,
    payload: dict[str, Any] | None = None,
) -> OutboxEvent:
    """Record an event in the current transaction; never call it after the commit."""
    event = OutboxEvent(
        topic=topic,
        event_type=event_type,
        entity_code=entity_code,
        property_code=property_code,
        payload=payload or {},
        occurred_at=utcnow(),
        processed_at=None,
        attempts=0,
    )
    session.add(event)
    await session.flush()
    logger.debug("event %s/%s %s", topic, event_type, entity_code)
    return event


def cursor_of(event: OutboxEvent) -> str:
    """An opaque position after ``event``: microseconds of ``occurred_at`` and the id."""
    micros = int(event.occurred_at.timestamp() * 1_000_000)
    return f"{micros}-{event.id.hex}"


def _parse_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    try:
        micros, hex_id = cursor.split("-", 1)
        return datetime.fromtimestamp(int(micros) / 1_000_000, tz=UTC), uuid.UUID(hex=hex_id)
    except ValueError as exc:
        raise DomainError("events.bad_cursor", "The cursor is not valid") from exc


async def list_after(
    session: AsyncSession,
    *,
    property_codes: list[str],
    kinds: set[tuple[str, str]],
    after: str | None,
    limit: int,
) -> list[OutboxEvent]:
    """Events of ``kinds`` (topic, type) for the properties, in order, after the cursor."""
    stmt = select(OutboxEvent).where(
        OutboxEvent.property_code.in_(property_codes),
        tuple_(OutboxEvent.topic, OutboxEvent.event_type).in_(sorted(kinds)),
    )
    if after:
        at, event_id = _parse_cursor(after)
        stmt = stmt.where(
            or_(
                OutboxEvent.occurred_at > at,
                and_(OutboxEvent.occurred_at == at, OutboxEvent.id > event_id),
            )
        )
    stmt = stmt.order_by(OutboxEvent.occurred_at, OutboxEvent.id).limit(limit)
    return list((await session.execute(stmt)).scalars())


async def exists(session: AsyncSession, *, topic: str, event_type: str, entity_code: str) -> bool:
    """True when such an event was recorded already (for once-only reports)."""
    result = await session.execute(
        select(OutboxEvent.id)
        .where(
            OutboxEvent.topic == topic,
            OutboxEvent.event_type == event_type,
            OutboxEvent.entity_code == entity_code,
        )
        .limit(1)
    )
    return result.first() is not None
