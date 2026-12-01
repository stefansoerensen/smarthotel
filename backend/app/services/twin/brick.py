"""The twin of a property as a Brick model (hub d44, ADR-0011).

Postgres stays the system of record; this module only describes it in Brick 1.4. Hotel terms that
Brick lacks (guest room, window and door contacts, door locks, some life-safety states) live in a
small chAIn extension whose classes are subclasses of Brick classes. Each point carries a timeseries
reference ``<property>/<room>/<key>`` (or ``<property>/<device>`` outside rooms) that the platform's
APIs understand.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from rdflib import OWL, RDF, RDFS, XSD, BNode, Graph, Literal, Namespace, URIRef
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.devices import catalogue, registry
from app.services.twin import rooms

if TYPE_CHECKING:
    from app.models.devices.device import Device
    from app.models.estate.property import Property
    from app.models.twin.room import Room, RoomPoint

BRICK = Namespace("https://brickschema.org/schema/Brick#")
REF = Namespace("https://brickschema.org/schema/Brick/ref#")
UNIT = Namespace("http://qudt.org/vocab/unit/")
QUDT = Namespace("http://qudt.org/schema/qudt/")
CHAIN = Namespace("urn:chain:sbm:")

BRICK_VERSION = "1.4"

# kind → (point class, equipment class or None)
_CLASSES: dict[str, tuple[URIRef, URIRef | None]] = {
    "temperature_sensor": (BRICK.Zone_Air_Temperature_Sensor, None),
    "thermostat": (BRICK.Zone_Air_Temperature_Setpoint, BRICK.Thermostat),
    "window_contact": (CHAIN.Window_Contact_Sensor, None),
    "door_contact": (CHAIN.Door_Contact_Sensor, None),
    "presence_sensor": (BRICK.Occupancy_Sensor, None),
    "humidity_sensor": (BRICK.Relative_Humidity_Sensor, None),
    "co2_sensor": (BRICK.CO2_Level_Sensor, None),
    "valve": (BRICK.Valve_Position_Command, BRICK.Heating_Valve),
    "fan_coil": (BRICK.On_Off_Command, BRICK.Fan_Coil_Unit),
    "light": (BRICK.Light_Command, BRICK.Luminaire),
    "blind": (BRICK.Position_Command, BRICK.Blind),
    "meter": (BRICK.Energy_Usage_Sensor, BRICK.Meter),
    "lock": (CHAIN.Lock_Command, CHAIN.Door_Lock),
    "leak_sensor": (BRICK.Leak_Alarm, BRICK.Leak_Detector_Equipment),
    "shutoff_valve": (BRICK.Valve_Command, BRICK.Isolation_Valve),
    "fire_alarm": (CHAIN.Fire_Alarm_Status, BRICK.Fire_Alarm),
    "smoke_detector": (BRICK.Smoke_Detection_Alarm, BRICK.Smoke_Detector),
    "smoke_extraction": (CHAIN.Smoke_Extraction_Status, BRICK.Fire_Safety_Equipment),
    "sprinkler": (CHAIN.Sprinkler_Status, BRICK.Fire_Safety_Equipment),
    "emergency_light": (CHAIN.Emergency_Lighting_Status, BRICK.Lighting_Equipment),
    "evacuation": (BRICK.Emergency_Alarm, BRICK.Fire_Safety_Equipment),
    "other": (BRICK.Point, None),
}

# chAIn extension: class → (Brick parent, label)
_EXTENSION_CLASSES: dict[URIRef, tuple[URIRef, str]] = {
    CHAIN.Guest_Room: (BRICK.Room, "Guest room"),
    CHAIN.Window_Contact_Sensor: (BRICK.Contact_Sensor, "Window contact sensor"),
    CHAIN.Door_Contact_Sensor: (BRICK.Contact_Sensor, "Door contact sensor"),
    CHAIN.Lock_Command: (BRICK.Command, "Door lock command"),
    CHAIN.Door_Lock: (BRICK.Access_Control_Equipment, "Door lock"),
    CHAIN.Fire_Alarm_Status: (BRICK.Alarm, "Fire alarm status"),
    CHAIN.Smoke_Extraction_Status: (BRICK.Status, "Smoke extraction status"),
    CHAIN.Sprinkler_Status: (BRICK.Status, "Sprinkler status"),
    CHAIN.Emergency_Lighting_Status: (BRICK.Status, "Emergency lighting status"),
}

_EXTENSION_PROPERTIES: dict[URIRef, tuple[URIRef, str]] = {
    CHAIN.hotelOsUnit: (XSD.string, "Unit name of the room in the Hotel OS (IT-203)"),
    CHAIN.occupancy: (XSD.string, "Occupancy from the Hotel OS: vacant, arriving, occupied"),
    CHAIN.writable: (XSD.boolean, "The platform may set this point"),
    CHAIN.safetyReadOnly: (XSD.boolean, "Life-safety point: seen, never controlled (ADR-0003)"),
    CHAIN.protocol: (XSD.string, "Field bus protocol of the device"),
    CHAIN.busAddress: (XSD.string, "Address of the device on its field bus"),
    CHAIN.gateway: (XSD.string, "Code of the property gateway the device sits behind"),
}

_UNITS: dict[str, URIRef] = {
    "°C": UNIT.DEG_C,
    "%": UNIT.PERCENT,
    "kWh": UNIT["KiloW-HR"],
    "ppm": UNIT.PPM,
}


def classes_of(kind: str) -> tuple[URIRef, URIRef | None]:
    """The Brick point class and equipment class (or None) of a device kind."""
    return _CLASSES.get(kind, _CLASSES["other"])


def extension_graph() -> Graph:
    """The chAIn extension: hotel classes as subclasses of Brick classes, and their properties."""
    graph = Graph()
    _bind(graph)
    for cls, (parent, label) in _EXTENSION_CLASSES.items():
        graph.add((cls, RDF.type, OWL.Class))
        graph.add((cls, RDFS.subClassOf, parent))
        graph.add((cls, RDFS.label, Literal(label)))
    for prop, (datatype, comment) in _EXTENSION_PROPERTIES.items():
        graph.add((prop, RDF.type, OWL.DatatypeProperty))
        graph.add((prop, RDFS.range, datatype))
        graph.add((prop, RDFS.comment, Literal(comment)))
    return graph


def site_namespace(property_code: str) -> Namespace:
    """Namespace of the entities of one property."""
    return Namespace(f"urn:chain:site:{property_code}/")


def _bind(graph: Graph) -> None:
    graph.bind("brick", BRICK)
    graph.bind("ref", REF)
    graph.bind("unit", UNIT)
    graph.bind("qudt", QUDT)
    graph.bind("chain", CHAIN)


async def model(session: AsyncSession, prop: Property) -> Graph:
    """The Brick model of ``prop``: building, floors, rooms, equipment and points."""
    graph = extension_graph()
    site = site_namespace(prop.code)
    graph.bind("site", site)
    building = site["building"]
    graph.add((building, RDF.type, BRICK.Building))
    graph.add((building, RDFS.label, Literal(prop.name)))

    room_list = await rooms.list_rooms(session, prop)
    room_iri: dict[str, URIRef] = {}
    for room in room_list:
        room_iri[room.code] = _add_room(graph, site, building, room)

    grouped = await rooms.points_of(session, [r.id for r in room_list])
    by_device: dict = {}
    for room in room_list:
        for point in grouped[room.id]:
            if point.device_id is not None:
                by_device[point.device_id] = (room, point)

    gateway_codes = {g.id: g.code for g in await registry.list_gateways(session, prop)}
    devices, _ = await registry.list_devices(session, prop, limit=100_000)
    for device in devices:
        room, point = by_device.get(device.id, (None, None))
        location = room_iri.get(room.code if room else (device.location or ""), building)
        _add_device(graph, site, prop, device, room, point, location, gateway_codes)
    return graph


def _add_room(graph: Graph, site: Namespace, building: URIRef, room: Room) -> URIRef:
    iri = site[f"room/{room.code}"]
    graph.add((iri, RDF.type, CHAIN.Guest_Room))
    graph.add((iri, RDFS.label, Literal(room.name)))
    graph.add((iri, CHAIN.hotelOsUnit, Literal(room.code)))
    if room.occupancy:
        graph.add((iri, CHAIN.occupancy, Literal(room.occupancy)))
    if room.floor:
        floor = site[f"floor/{room.floor}"]
        graph.add((floor, RDF.type, BRICK.Floor))
        graph.add((floor, RDFS.label, Literal(f"Etage {room.floor}")))
        graph.add((floor, BRICK.isPartOf, building))
        graph.add((iri, BRICK.isPartOf, floor))
    else:
        graph.add((iri, BRICK.isPartOf, building))
    return iri


def _add_device(
    graph: Graph,
    site: Namespace,
    prop: Property,
    device: Device,
    room: Room | None,
    point: RoomPoint | None,
    location: URIRef,
    gateway_codes: dict,
) -> None:
    point_class, equipment_class = classes_of(device.kind)
    safety = catalogue.is_safety(device.kind)
    writable = bool(point.writable) if point is not None else bool(device.controllable)
    writable = writable and not safety

    iri = site[f"point/{device.code}"]
    graph.add((iri, RDF.type, point_class))
    graph.add((iri, RDFS.label, Literal(device.name)))
    graph.add((iri, CHAIN.writable, Literal(writable)))
    if safety:
        graph.add((iri, CHAIN.safetyReadOnly, Literal(True)))
    unit = _UNITS.get(point.unit or "") if point is not None else None
    if unit is not None:
        graph.add((iri, BRICK.hasUnit, unit))
        graph.add((unit, RDF.type, QUDT.Unit))

    reference = BNode()
    timeseries = f"{prop.code}/{room.code}/{point.key}" if room and point else None
    graph.add((reference, RDF.type, REF.TimeseriesReference))
    graph.add((reference, REF.hasTimeseriesId, Literal(timeseries or f"{prop.code}/{device.code}")))
    graph.add((iri, REF.hasExternalReference, reference))

    carrier = iri
    if equipment_class is not None:
        equipment = site[f"equip/{device.code}"]
        graph.add((equipment, RDF.type, equipment_class))
        graph.add((equipment, RDFS.label, Literal(device.name)))
        graph.add((equipment, BRICK.hasLocation, location))
        graph.add((equipment, BRICK.hasPoint, iri))
        graph.add((iri, BRICK.isPointOf, equipment))
        carrier = equipment
    else:
        # Brick points have no location of their own; a bare sensor is a point of its room.
        graph.add((location, BRICK.hasPoint, iri))
        graph.add((iri, BRICK.isPointOf, location))
    graph.add((carrier, CHAIN.protocol, Literal(device.protocol)))
    if device.address:
        graph.add((carrier, CHAIN.busAddress, Literal(device.address)))
    if device.gateway_id in gateway_codes:
        graph.add((carrier, CHAIN.gateway, Literal(gateway_codes[device.gateway_id])))


async def turtle(session: AsyncSession, prop: Property) -> str:
    """The Brick model of ``prop`` serialised as Turtle."""
    return (await model(session, prop)).serialize(format="turtle")
