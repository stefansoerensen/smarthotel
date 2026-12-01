"""Point-to-point test of every data point at commissioning (SB6 task 4, HT-246, E-67)."""

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.platform.outbox_event import OutboxEvent
from tests.factories import auth_headers, create_property, create_tenant, events_of


async def _setup(client: AsyncClient, db: AsyncSession, headers: dict[str, str]) -> str:
    code = str((await create_property(db)).code)
    await client.post(
        f"/api/properties/{code}/room-types",
        json={"code": "STD", "name": "Standard", "standard_points": True},
        headers=headers,
    )
    await client.post(
        f"/api/properties/{code}/rollout",
        json={"room_type_code": "STD", "room_codes": ["101", "102"]},
        headers=headers,
    )
    return code


def _url(code: str, room: str, key: str) -> str:
    return f"/api/properties/{code}/rooms/{room}/points/{key}/commissioning"


async def test_points_are_marked_passed_or_failed_and_counted(
    client: AsyncClient, db: AsyncSession, admin_headers: dict[str, str]
) -> None:
    code = await _setup(client, db, admin_headers)

    passed = await client.put(
        _url(code, "101", "temperature"), json={"result": "passed"}, headers=admin_headers
    )
    assert passed.status_code == 200, passed.text
    point = next(p for p in passed.json()["points"] if p["key"] == "temperature")
    assert point["commissioning"] == "passed"
    assert point["commissioned_at"] is not None
    assert point["commissioned_by"].startswith("admin-")

    failed = await client.put(
        _url(code, "101", "window"),
        json={"result": "failed", "note": "Kontakt meldet nicht"},
        headers=admin_headers,
    )
    assert failed.status_code == 200, failed.text
    assert await events_of(db, "dataquality", f"{code}/101/window") == ["rule_violated"]
    payload = (
        await db.execute(
            select(OutboxEvent.payload).where(OutboxEvent.entity_code == f"{code}/101/window")
        )
    ).scalar_one()
    assert payload["catalogue_id"] == "E-67"
    assert payload["rule"] == "commissioning.point_to_point"
    assert payload["note"] == "Kontakt meldet nicht"

    summary = (
        await client.get(f"/api/properties/{code}/commissioning", headers=admin_headers)
    ).json()
    assert summary["total"] == 14
    assert summary["passed"] == 1
    assert summary["failed"] == 1
    assert summary["open"] == 12
    assert summary["rooms"][0] == {
        "room_code": "101",
        "total": 7,
        "passed": 1,
        "failed": 1,
        "open": 5,
    }

    again = await client.put(
        _url(code, "101", "window"), json={"result": "passed"}, headers=admin_headers
    )
    window = next(p for p in again.json()["points"] if p["key"] == "window")
    assert window["commissioning"] == "passed"
    assert window["commissioning_note"] is None
    assert await events_of(db, "dataquality", f"{code}/101/window") == ["rule_violated"]


async def test_only_passed_or_failed_is_accepted(
    client: AsyncClient, db: AsyncSession, admin_headers: dict[str, str]
) -> None:
    code = await _setup(client, db, admin_headers)
    response = await client.put(
        _url(code, "101", "temperature"), json={"result": "maybe"}, headers=admin_headers
    )
    assert response.status_code == 422


async def test_commissioning_of_another_tenant_is_not_found(
    client: AsyncClient, db: AsyncSession, admin_headers: dict[str, str]
) -> None:
    code = await _setup(client, db, admin_headers)
    other = await auth_headers(db, role="operator", tenant=await create_tenant(db))
    response = await client.put(
        _url(code, "101", "temperature"), json={"result": "passed"}, headers=other
    )
    assert response.status_code == 404
    summary = await client.get(f"/api/properties/{code}/commissioning", headers=other)
    assert summary.status_code == 404
