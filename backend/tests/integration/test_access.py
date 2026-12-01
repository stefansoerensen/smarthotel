"""Room keys issued by the Hotel OS, held by Smart Building (SB7, hub d45, ADR-0013)."""

import json
import uuid
from pathlib import Path

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.integration import occupancy
from app.services.twin import rooms, templates
from tests.factories import auth_headers, create_property, create_tenant, events_of

CONTRACTS = Path(__file__).resolve().parents[3] / "contracts" / "hotel-os-v1"
KEY = "inbox-key-0123456789"


@pytest.fixture(autouse=True)
def _inbox_key(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.config import settings

    monkeypatch.setattr(settings, "hotel_os_inbox_key", KEY)


async def _setup(db: AsyncSession) -> tuple[str, str]:
    prop = await create_property(db)
    room_type = await templates.create_room_type(
        db, prop, code="STD", name="Standard", standard_points=True
    )
    await rooms.rollout(db, prop, room_type, ["101", "102"])
    hotel_os_code = f"A{uuid.uuid4().hex[:6].upper()}"
    await occupancy.save_link(
        db,
        prop,
        hotel_os_property_code=hotel_os_code,
        enabled=True,
        comfort_setpoint=21,
        eco_setpoint=17,
    )
    return prop.code, hotel_os_code


def _url(hotel_os_code: str) -> str:
    return f"/api/integrations/hotel-os/access/{hotel_os_code}/api/v1/keys"


BEARER = {"Authorization": f"Bearer {KEY}"}


def _body(room: str = "101") -> dict:
    body = json.loads((CONTRACTS / "access-key-request.json").read_text())
    body["room"] = room
    return body


async def test_the_hotel_os_issues_a_key_and_gets_id_and_pin(
    client: AsyncClient, db: AsyncSession, admin_headers: dict[str, str]
) -> None:
    code, hotel_os_code = await _setup(db)
    response = await client.post(_url(hotel_os_code), json=_body(), headers=BEARER)
    assert response.status_code == 201, response.text
    data = response.json()
    contract = json.loads((CONTRACTS / "access-key-response.json").read_text())
    assert set(data) == set(contract)
    assert len(data["pin"]) == 6 and data["pin"].isdigit()

    again = await client.post(_url(hotel_os_code), json=_body(), headers=BEARER)
    assert again.status_code == 200
    assert again.json() == data

    listed = await client.get(f"/api/properties/{code}/access-keys", headers=admin_headers)
    assert listed.status_code == 200, listed.text
    [key] = listed.json()["items"]
    assert key["room_code"] == "101"
    assert key["reservation_code"] == "R-2041"
    assert key["status"] == "active"
    assert "pin" not in key and "holder" not in key
    assert await events_of(db, "access", f"{code}/101") == ["key_issued"]


async def test_a_revoked_key_forgets_its_holder(
    client: AsyncClient, db: AsyncSession, admin_headers: dict[str, str]
) -> None:
    code, hotel_os_code = await _setup(db)
    key_id = (await client.post(_url(hotel_os_code), json=_body(), headers=BEARER)).json()["id"]

    deleted = await client.delete(f"{_url(hotel_os_code)}/{key_id}", headers=BEARER)
    assert deleted.status_code == 204, deleted.text
    again = await client.delete(f"{_url(hotel_os_code)}/{key_id}", headers=BEARER)
    assert again.status_code == 404

    listed = await client.get(
        f"/api/properties/{code}/access-keys?include_revoked=true", headers=admin_headers
    )
    [key] = listed.json()["items"]
    assert key["status"] == "revoked"
    assert key["revoked_at"] is not None
    from app.services.access import keys

    stored = await keys.get_key(db, uuid.UUID(key_id))
    assert stored.holder is None and stored.pin is None
    assert await events_of(db, "access", f"{code}/101") == ["key_issued", "key_revoked"]


async def test_unknown_rooms_properties_and_keys_are_refused(
    client: AsyncClient, db: AsyncSession
) -> None:
    _, hotel_os_code = await _setup(db)
    assert (await client.post(_url(hotel_os_code), json=_body())).status_code == 401
    wrong = {"Authorization": "Bearer wrong"}
    assert (await client.post(_url(hotel_os_code), json=_body(), headers=wrong)).status_code == 401
    assert (await client.post(_url("NOPE"), json=_body(), headers=BEARER)).status_code == 404
    unknown_room = await client.post(_url(hotel_os_code), json=_body("999"), headers=BEARER)
    assert unknown_room.status_code == 422, unknown_room.text


async def test_access_keys_of_another_tenant_are_not_found(
    client: AsyncClient, db: AsyncSession
) -> None:
    code, _ = await _setup(db)
    other = await auth_headers(db, role="operator", tenant=await create_tenant(db))
    response = await client.get(f"/api/properties/{code}/access-keys", headers=other)
    assert response.status_code == 404
