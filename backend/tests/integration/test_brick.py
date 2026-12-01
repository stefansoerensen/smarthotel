"""The twin of a property as a Brick model (hub d44, ADR-0011)."""

from functools import lru_cache

from httpx import AsyncClient
from pyshacl import validate
from rdflib import OWL, RDF, Graph, Literal, URIRef
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.twin import brick
from tests.factories import auth_headers, create_property, create_tenant
from tests.unit.test_brick_mapping import brick_ontology


async def _property_with_rooms(
    client: AsyncClient, db: AsyncSession, headers: dict[str, str], tenant=None
) -> str:
    code = str((await create_property(db, tenant=tenant)).code)
    await client.post(
        f"/api/properties/{code}/room-types",
        json={"code": "STD", "name": "Standardzimmer", "standard_points": True},
        headers=headers,
    )
    await client.post(
        f"/api/properties/{code}/rollout",
        json={"room_type_code": "STD", "room_codes": ["101", "102"], "floor": "1"},
        headers=headers,
    )
    response = await client.post(
        f"/api/properties/{code}/devices",
        json={
            "code": "BMA-1",
            "name": "Brandmeldezentrale",
            "kind": "fire_alarm",
            "protocol": "bacnet",
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return code


async def _export(client: AsyncClient, code: str, headers: dict[str, str]) -> Graph:
    response = await client.get(f"/api/properties/{code}/brick", headers=headers)
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/turtle")
    return Graph().parse(data=response.text, format="turtle")


@lru_cache(maxsize=1)
def _defined() -> set[URIRef]:
    onto = brick_ontology()
    return {s for s in onto.subjects() if isinstance(s, URIRef)}


async def test_export_uses_only_what_brick_defines(
    client: AsyncClient, db: AsyncSession, admin_headers: dict[str, str]
) -> None:
    code = await _property_with_rooms(client, db, admin_headers)
    model = await _export(client, code, admin_headers)
    onto = brick_ontology()
    for cls in set(model.objects(None, RDF.type)):
        if str(cls).startswith(str(brick.BRICK)):
            assert (cls, RDF.type, OWL.Class) in onto, cls
    for predicate in set(model.predicates()):
        if str(predicate).startswith((str(brick.BRICK), str(brick.REF))):
            assert predicate in _defined(), predicate


async def test_export_describes_rooms_points_and_safety(
    client: AsyncClient, db: AsyncSession, admin_headers: dict[str, str]
) -> None:
    code = await _property_with_rooms(client, db, admin_headers)
    model = await _export(client, code, admin_headers)
    site = brick.site_namespace(code)
    room, floor = site["room/101"], site["floor/1"]

    assert (room, RDF.type, brick.CHAIN.Guest_Room) in model
    assert (room, brick.BRICK.isPartOf, floor) in model
    assert (floor, brick.BRICK.isPartOf, site["building"]) in model
    assert (room, brick.CHAIN.hotelOsUnit, Literal("101")) in model

    temperature = site["point/101-TEMPERATURE"]
    assert (temperature, RDF.type, brick.BRICK.Zone_Air_Temperature_Sensor) in model
    assert (temperature, brick.BRICK.isPointOf, room) in model
    reference = model.value(temperature, brick.REF.hasExternalReference)
    assert model.value(reference, brick.REF.hasTimeseriesId) == Literal(f"{code}/101/temperature")

    setpoint = site["point/101-SETPOINT"]
    assert (site["equip/101-SETPOINT"], brick.BRICK.hasPoint, setpoint) in model
    assert model.value(setpoint, brick.CHAIN.writable) == Literal(True)

    fire = site["point/BMA-1"]
    assert (fire, RDF.type, brick.CHAIN.Fire_Alarm_Status) in model
    assert (site["equip/BMA-1"], RDF.type, brick.BRICK.Fire_Alarm) in model
    assert (site["equip/BMA-1"], brick.BRICK.hasLocation, site["building"]) in model
    assert model.value(fire, brick.CHAIN.safetyReadOnly) == Literal(True)
    assert model.value(fire, brick.CHAIN.writable) == Literal(False)


async def test_export_passes_brick_shapes(
    client: AsyncClient, db: AsyncSession, admin_headers: dict[str, str]
) -> None:
    code = await _property_with_rooms(client, db, admin_headers)
    model = await _export(client, code, admin_headers)
    conforms, _, text = validate(
        model + brick.extension_graph(),
        shacl_graph=brick_ontology(),
        ont_graph=brick_ontology(),
        inference="rdfs",
        allow_warnings=True,
    )
    assert conforms, text


async def test_export_of_another_tenant_is_not_found(
    client: AsyncClient, db: AsyncSession, admin_headers: dict[str, str]
) -> None:
    code = await _property_with_rooms(client, db, admin_headers)
    other = await auth_headers(db, role="operator", tenant=await create_tenant(db))
    response = await client.get(f"/api/properties/{code}/brick", headers=other)
    assert response.status_code == 404
