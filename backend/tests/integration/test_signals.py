"""Signals for the Hotel OS in the names of the event catalogue, and the v2 feed (SB6 task 3)."""

import json
import uuid
from datetime import timedelta
from pathlib import Path

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.platform.outbox_event import OutboxEvent
from app.services.integration import occupancy
from app.services.twin import observe, rooms, templates
from app.workers import jobs
from tests.factories import NOW, create_property, events_of

CONTRACTS = Path(__file__).resolve().parents[3] / "contracts" / "hotel-os-v2"
KEY = "inbox-key-0123456789"


async def _rooms(db: AsyncSession, codes: list[str], gateway_code: str | None = None):
    prop = await create_property(db)
    room_type = await templates.create_room_type(
        db, prop, code="STD", name="Standard", standard_points=True
    )
    await rooms.rollout(db, prop, room_type, codes, gateway_code=gateway_code)
    return prop


async def _payload(db: AsyncSession, topic: str, entity: str) -> dict:
    rows = await db.execute(
        select(OutboxEvent.payload)
        .where(OutboxEvent.topic == topic, OutboxEvent.entity_code == entity)
        .order_by(OutboxEvent.occurred_at)
    )
    return list(rows.scalars())[-1]


async def _stay(db, prop, code: str, occupancy_state: str, mode: str, at, reservation="R1"):
    room = await rooms.get_room(db, prop, code)
    await rooms.apply_mode(
        db,
        prop,
        room,
        occupancy=occupancy_state,
        mode=mode,
        reservation_code=reservation if occupancy_state != "vacant" else None,
        setpoint=21,
        now=at,
    )
    return room


async def test_departure_sends_a_cleaning_signal_with_usage(db: AsyncSession) -> None:
    prop = await _rooms(db, ["101", "102"])
    for code in ("101", "102"):
        await _stay(db, prop, code, "occupied", "comfort", NOW)
    used = await rooms.get_room(db, prop, "101")
    await rooms.simulate_inputs(db, used, window=None, presence=True, now=NOW + timedelta(hours=2))
    await observe.observe_rooms(db, prop, [used], now=NOW + timedelta(hours=2))

    for code in ("101", "102"):
        await _stay(db, prop, code, "vacant", "eco", NOW + timedelta(days=1))

    assert await events_of(db, "cleaning", f"{prop.code}/101") == ["task_created"]
    first = await _payload(db, "cleaning", f"{prop.code}/101")
    second = await _payload(db, "cleaning", f"{prop.code}/102")
    assert first["catalogue_id"] == "E-16"
    assert first["reason"] == "departure"
    assert first["used"] is True
    assert first["reservation_code"] == "R1"
    assert second["used"] is False

    await _stay(db, prop, "101", "vacant", "eco", NOW + timedelta(days=1, hours=1))
    assert await events_of(db, "cleaning", f"{prop.code}/101") == ["task_created"]


async def test_device_and_gateway_status_changes_are_published(
    client: AsyncClient, db: AsyncSession, admin_headers: dict[str, str]
) -> None:
    code = str((await create_property(db)).code)
    base = f"/api/properties/{code}"
    await client.post(
        f"{base}/gateways", json={"code": "GW", "name": "Technik"}, headers=admin_headers
    )
    await client.post(
        f"{base}/room-types",
        json={"code": "STD", "name": "Standard", "standard_points": True},
        headers=admin_headers,
    )
    await client.post(
        f"{base}/rollout",
        json={"room_type_code": "STD", "room_codes": ["101"], "gateway_code": "GW"},
        headers=admin_headers,
    )
    token = (await client.post(f"{base}/gateways/GW/token", headers=admin_headers)).json()["token"]
    edge = {"Authorization": f"Bearer {token}"}

    async def beat(ok: bool) -> None:
        response = await client.post(
            "/edge/v1/heartbeat",
            json={"sent_at": NOW.isoformat(), "health": [{"device_code": "101-VALVE", "ok": ok}]},
            headers=edge,
        )
        assert response.status_code == 200, response.text

    await beat(True)
    await beat(False)
    await beat(False)
    await beat(True)
    assert await events_of(db, "device", f"{code}/101-VALVE") == [
        "registered",
        "status_changed",
        "status_changed",
    ]
    payload = await _payload(db, "device", f"{code}/101-VALVE")
    assert payload == {
        "catalogue_id": "E-69",
        "status": "ok",
        "previous": "fault",
        "unit_name": "101",
    }

    await jobs.observe_all(db, now=NOW + timedelta(minutes=5))
    gateway_events = await events_of(db, "gateway", f"{code}/GW")
    assert gateway_events[-1] == "status_changed"
    assert (await _payload(db, "gateway", f"{code}/GW"))["status"] == "offline"
    await jobs.observe_all(db, now=NOW + timedelta(minutes=6))
    assert (await events_of(db, "gateway", f"{code}/GW")).count("status_changed") == 1


async def test_v2_feed_serves_catalogue_events_with_a_cursor(
    client: AsyncClient, db: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.core.config import settings

    monkeypatch.setattr(settings, "hotel_os_inbox_key", KEY)
    hotel_os_code = f"V2{uuid.uuid4().hex[:6].upper()}"
    prop = await _rooms(db, ["101"])
    await occupancy.save_link(
        db,
        prop,
        hotel_os_property_code=hotel_os_code,
        enabled=True,
        comfort_setpoint=21,
        eco_setpoint=17,
    )
    other = await _rooms(db, ["101"])
    await _stay(db, prop, "101", "vacant", "eco", NOW)
    for target in (prop, other):
        room = await rooms.get_room(db, target, "101")
        await rooms.simulate_inputs(db, room, window=None, presence=True, now=NOW)
        await observe.observe_rooms(db, target, [room], now=NOW)
    await db.commit()

    url = f"/api/integrations/hotel-os/v2/events?property_code={hotel_os_code}"
    assert (await client.get(url)).status_code == 401
    assert (await client.get(url, headers={"X-Api-Key": "wrong"})).status_code == 401
    missing = "/api/integrations/hotel-os/v2/events?property_code=NOPE"
    assert (await client.get(missing, headers={"X-Api-Key": KEY})).status_code == 404

    served = await client.get(url, headers={"X-Api-Key": KEY})
    assert served.status_code == 200, served.text
    body = served.json()
    contract = json.loads((CONTRACTS / "events-response.json").read_text())
    assert set(body) == set(contract)
    assert set(body["items"][0]) == set(contract["items"][0])
    assert [item["type"] for item in body["items"]] == ["room.status_changed"]
    item = body["items"][0]
    assert item["catalogue_id"] == "E-15"
    assert item["unit_name"] == "101"
    assert item["payload"]["proposal"] == "occupied_unexpected"

    again = await client.get(f"{url}&after={body['next_cursor']}", headers={"X-Api-Key": KEY})
    assert again.json()["items"] == []
    assert again.json()["next_cursor"] == body["next_cursor"]

    room = await rooms.get_room(db, prop, "101")
    await rooms.simulate_inputs(db, room, window=None, presence=None, values={}, now=NOW)
    point = next(p for p in (await rooms.points_of(db, [room.id]))[room.id] if p.key == "presence")
    point.value = 0.0
    await observe.observe_rooms(db, prop, [room], now=NOW)
    await db.commit()
    later = await client.get(f"{url}&after={body['next_cursor']}", headers={"X-Api-Key": KEY})
    assert [i["type"] for i in later.json()["items"]] == ["room.status_changed"]
    assert later.json()["items"][0]["payload"]["proposal"] is None
