"""Existing rooms with a chAIn Edge Digitalizer: measured only, never controlled (hub b63, d40)."""

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.edge.command import Command
from app.services.estate import properties
from app.services.twin import rooms
from tests.factories import NOW, create_property, events_of


async def test_a_chain_edge_room_type_measures_only(
    client: AsyncClient, db: AsyncSession, admin_headers: dict[str, str]
) -> None:
    code = str((await create_property(db)).code)
    base = f"/api/properties/{code}"
    created = await client.post(
        f"{base}/room-types",
        json={"code": "BEST", "name": "Bestandszimmer", "preset": "chain_edge"},
        headers=admin_headers,
    )
    assert created.status_code == 201, created.text
    points = created.json()["points"]
    assert [p["key"] for p in points] == ["temperature", "humidity", "co2", "presence"]
    assert {p["protocol"] for p in points} == {"chain_edge"}
    assert not any(p["writable"] for p in points)

    catalogue = (await client.get("/api/device-catalogue", headers=admin_headers)).json()
    assert "chain_edge" in catalogue["protocols"]

    await client.post(
        f"{base}/rollout",
        json={"room_type_code": "BEST", "room_codes": ["201"]},
        headers=admin_headers,
    )
    prop = await properties.get_property(db, code)
    room = await rooms.get_room(db, prop, "201")
    changed, written, _ = await rooms.apply_mode(
        db,
        prop,
        room,
        occupancy="occupied",
        mode="comfort",
        reservation_code="R1",
        setpoint=21,
        now=NOW,
    )
    assert changed is True and written is None
    assert (await db.execute(select(Command))).scalars().all() == []

    tile = (
        await client.post(
            f"{base}/simulator/rooms/201", json={"values": {"humidity": 80}}, headers=admin_headers
        )
    ).json()
    assert tile["alarms"] == ["humidity"]
    assert await events_of(db, "ticket", f"{code}/201/humidity") == ["created"]
