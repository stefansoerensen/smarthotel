"""What the room sensors see: presence, status proposal, alarms and the leak rule (SB6 task 2)."""

from datetime import timedelta

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.edge.command import Command
from app.services.estate import properties
from app.services.twin import observe, rooms
from tests.factories import NOW, create_property, events_of

EXTRA_POINTS = [
    {"key": "humidity", "label": "Luftfeuchte", "kind": "humidity_sensor", "unit": "%"},
    {"key": "co2", "label": "CO2", "kind": "co2_sensor", "unit": "ppm"},
    {"key": "leak", "label": "Leckage Bad", "kind": "leak_sensor"},
    {"key": "water_valve", "label": "Absperrventil", "kind": "shutoff_valve", "writable": True},
]


async def _setup(
    client: AsyncClient, db: AsyncSession, headers: dict[str, str], gateway: bool = False
) -> str:
    code = str((await create_property(db)).code)
    base = f"/api/properties/{code}"
    if gateway:
        await client.post(
            f"{base}/gateways", json={"code": "GW-01", "name": "Technik"}, headers=headers
        )
    await client.post(
        f"{base}/room-types",
        json={"code": "STD", "name": "Standard", "standard_points": True},
        headers=headers,
    )
    for point in EXTRA_POINTS:
        response = await client.post(f"{base}/room-types/STD/points", json=point, headers=headers)
        assert response.status_code == 201, response.text
    rollout = {"room_type_code": "STD", "room_codes": ["101"]}
    if gateway:
        rollout["gateway_code"] = "GW-01"
    await client.post(f"{base}/rollout", json=rollout, headers=headers)
    return code


async def _simulate(client: AsyncClient, code: str, headers: dict[str, str], **body) -> dict:
    response = await client.post(
        f"/api/properties/{code}/simulator/rooms/101", json=body, headers=headers
    )
    assert response.status_code == 200, response.text
    return response.json()


async def _set_occupancy(db: AsyncSession, code: str, occupancy: str, mode: str) -> None:
    prop = await properties.get_property(db, code)
    room = await rooms.get_room(db, prop, "101")
    await rooms.apply_mode(
        db, prop, room, occupancy=occupancy, mode=mode, reservation_code=None, setpoint=21, now=NOW
    )


async def test_presence_in_a_vacant_room_becomes_a_status_proposal(
    client: AsyncClient, db: AsyncSession, admin_headers: dict[str, str]
) -> None:
    code = await _setup(client, db, admin_headers)
    await _set_occupancy(db, code, "vacant", "eco")

    room = await _simulate(client, code, admin_headers, presence=True)
    assert room["sensed"] == "present"
    assert room["presence_seen_at"] is not None
    assert room["status_proposal"] == "occupied_unexpected"
    assert await events_of(db, "room", f"{code}/101") == [
        "created",
        "mode_changed",
        "status_changed",
    ]

    room = await _simulate(client, code, admin_headers, presence=False)
    assert room["sensed"] == "absent"
    assert room["status_proposal"] is None
    assert (await events_of(db, "room", f"{code}/101")).count("status_changed") == 2


async def test_no_presence_for_a_day_in_an_occupied_room_is_proposed(
    client: AsyncClient, db: AsyncSession, admin_headers: dict[str, str]
) -> None:
    code = await _setup(client, db, admin_headers)
    await _set_occupancy(db, code, "occupied", "comfort")
    await _simulate(client, code, admin_headers, presence=False)
    prop = await properties.get_property(db, code)

    await observe.observe_property(db, prop, now=NOW + timedelta(hours=23))
    assert (await rooms.get_room(db, prop, "101")).status_proposal is None

    await observe.observe_property(db, prop, now=NOW + timedelta(hours=25))
    assert (await rooms.get_room(db, prop, "101")).status_proposal == "no_presence_24h"


async def test_humidity_and_co2_open_and_close_tickets_once(
    client: AsyncClient, db: AsyncSession, admin_headers: dict[str, str]
) -> None:
    code = await _setup(client, db, admin_headers)

    room = await _simulate(client, code, admin_headers, values={"humidity": 75, "co2": 1600})
    assert room["alarms"] == ["co2", "humidity"]
    await _simulate(client, code, admin_headers, values={"humidity": 78})
    assert await events_of(db, "ticket", f"{code}/101/humidity") == ["created"]
    assert await events_of(db, "ticket", f"{code}/101/co2") == ["created"]

    room = await _simulate(client, code, admin_headers, values={"humidity": 55})
    assert room["alarms"] == ["co2"]
    assert await events_of(db, "ticket", f"{code}/101/humidity") == ["created", "resolved"]


async def test_a_leak_closes_the_shutoff_valve(
    client: AsyncClient, db: AsyncSession, admin_headers: dict[str, str]
) -> None:
    code = await _setup(client, db, admin_headers)
    room = await _simulate(client, code, admin_headers, values={"leak": 1})
    assert room["alarms"] == ["leak"]
    valve = next(p for p in room["points"] if p["key"] == "water_valve")
    assert valve["value"] == 0
    assert valve["source"] == "rule"


async def test_the_simulator_cannot_set_writable_points(
    client: AsyncClient, db: AsyncSession, admin_headers: dict[str, str]
) -> None:
    code = await _setup(client, db, admin_headers)
    response = await client.post(
        f"/api/properties/{code}/simulator/rooms/101",
        json={"values": {"water_valve": 1}},
        headers=admin_headers,
    )
    assert response.status_code == 422, response.text


async def test_a_leak_reported_by_the_gateway_queues_a_close_command(
    client: AsyncClient, db: AsyncSession, admin_headers: dict[str, str]
) -> None:
    code = await _setup(client, db, admin_headers, gateway=True)
    base = f"/api/properties/{code}"
    token = (await client.post(f"{base}/gateways/GW-01/token", headers=admin_headers)).json()[
        "token"
    ]
    response = await client.post(
        "/edge/v1/readings",
        json={
            "readings": [
                {"device_code": "101-LEAK", "value": 1, "measured_at": NOW.isoformat()},
            ]
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200, response.text
    assert response.json() == {"accepted": 1, "ignored": 0}

    commands = (await db.execute(select(Command))).scalars().all()
    assert [(c.point_key, c.value) for c in commands] == [("water_valve", 0.0)]
    room = (await client.get(f"{base}/rooms/101", headers=admin_headers)).json()
    assert room["alarms"] == ["leak"]
