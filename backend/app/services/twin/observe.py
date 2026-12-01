"""What the room sensors see, turned into proposals and alarms (SB6, HT-211/219/239).

Deterministic rules (d12): the platform proposes a room status to the Hotel OS but never sets it,
opens one ticket per alarm and closes it when the value is back, and on a leak closes the room's
shut-off valves. Events carry the names of the shared event catalogue:

- E-15 ``room.status_changed`` — a status proposal from presence (HT-239)
- E-19 ``ticket.created`` / E-20 ``ticket.resolved`` — humidity, CO₂, leak (HT-211, HT-219)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.platform import events
from app.services.twin import rooms

if TYPE_CHECKING:
    from app.models.estate.property import Property
    from app.models.twin.room import Room, RoomPoint

NO_PRESENCE_AFTER = timedelta(hours=24)


@dataclass(frozen=True)
class AlarmRule:
    """A threshold on the points of one kind."""

    name: str
    kind: str
    limit: float
    severity: str
    message: str


ALARM_RULES: tuple[AlarmRule, ...] = (
    AlarmRule("humidity", "humidity_sensor", 70.0, "Today", "Luftfeuchte über 70 %"),
    AlarmRule("co2", "co2_sensor", 1500.0, "Attention", "CO₂ über 1 500 ppm"),
    AlarmRule("leak", "leak_sensor", 0.5, "Blocker", "Leckage gemeldet, Wasser abgesperrt"),
)

PROPOSALS = {
    "occupied_unexpected": "Präsenz in einem laut Hotel OS freien Zimmer",
    "no_presence_24h": "Belegt, aber seit 24 Stunden keine Präsenz",
}


def _entity(prop: Property, room: Room) -> str:
    return f"{prop.code}/{room.code}"


def _proposal(room: Room, now: datetime) -> str | None:
    if room.occupancy == "vacant" and room.sensed == "present":
        return "occupied_unexpected"
    if room.occupancy == "occupied" and room.sensed != "present":
        last = room.presence_seen_at or room.mode_since
        if last is not None and now - last > NO_PRESENCE_AFTER:
            return "no_presence_24h"
    return None


async def observe_room(
    session: AsyncSession,
    prop: Property,
    room: Room,
    points: list[RoomPoint],
    *,
    now: datetime,
) -> list[RoomPoint]:
    """Apply the rules to one room; returns points written behind a gateway (to be commanded)."""
    presence = [p for p in points if p.kind == "presence_sensor" and p.value is not None]
    if presence:
        present = any(p.value >= 0.5 for p in presence)
        seen = [p.value_at for p in presence if p.value >= 0.5 and p.value_at is not None]
        if seen:
            latest = max(seen)
            if room.presence_seen_at is None or latest > room.presence_seen_at:
                room.presence_seen_at = latest
        sensed = "present" if present else "absent"
        if sensed != room.sensed:
            room.sensed = sensed
            room.sensed_since = now

    proposal = _proposal(room, now)
    if proposal != room.status_proposal:
        room.status_proposal = proposal
        await events.emit(
            session,
            topic="room",
            event_type="status_changed",
            entity_code=_entity(prop, room),
            property_code=prop.code,
            payload={
                "catalogue_id": "E-15",
                "unit_name": room.code,
                "proposal": proposal,
                "reason": PROPOSALS.get(proposal or ""),
                "sensed": room.sensed,
                "occupancy": room.occupancy,
            },
        )

    active: dict[str, tuple[AlarmRule, float]] = {}
    for rule in ALARM_RULES:
        for point in points:
            if point.kind == rule.kind and point.value is not None and point.value > rule.limit:
                active[rule.name] = (rule, point.value)
    before = set(room.alarms or [])
    for name in sorted(set(active) - before):
        rule, value = active[name]
        await events.emit(
            session,
            topic="ticket",
            event_type="created",
            entity_code=f"{_entity(prop, room)}/{name}",
            property_code=prop.code,
            payload={
                "catalogue_id": "E-19",
                "unit_name": room.code,
                "kind": name,
                "severity": rule.severity,
                "message": f"Zimmer {room.code}: {rule.message}",
                "value": value,
            },
        )
    for name in sorted(before - set(active)):
        await events.emit(
            session,
            topic="ticket",
            event_type="resolved",
            entity_code=f"{_entity(prop, room)}/{name}",
            property_code=prop.code,
            payload={"catalogue_id": "E-20", "unit_name": room.code, "kind": name},
        )
    room.alarms = sorted(active)

    to_command: list[RoomPoint] = []
    if "leak" in active and "leak" not in before:
        for point in points:
            if point.kind == "shutoff_valve" and point.writable:
                written, behind_gateway = await rooms.write_point(
                    session, room, point.key, 0.0, now=now, source="rule"
                )
                if behind_gateway:
                    to_command.append(written)
    await session.flush()
    return to_command


async def observe_rooms(
    session: AsyncSession, prop: Property, room_list: list[Room], *, now: datetime
) -> list[RoomPoint]:
    """Observe several rooms of ``prop``; returns the points to command."""
    grouped = await rooms.points_of(session, [r.id for r in room_list])
    to_command: list[RoomPoint] = []
    for room in room_list:
        to_command += await observe_room(session, prop, room, grouped[room.id], now=now)
    return to_command


async def observe_property(
    session: AsyncSession, prop: Property, *, now: datetime
) -> list[RoomPoint]:
    """Observe every room of ``prop`` (also run periodically for the time-based proposals)."""
    return await observe_rooms(session, prop, await rooms.list_rooms(session, prop), now=now)
