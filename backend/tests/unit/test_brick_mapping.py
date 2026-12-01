"""Every device kind has a place in Brick (ADR-0011)."""

from functools import lru_cache
from pathlib import Path

from rdflib import OWL, RDF, RDFS, Graph, URIRef

from app.services.devices import catalogue
from app.services.twin import brick

BRICK_TTL = Path(__file__).parent.parent / "fixtures" / "brick" / "Brick-1.4.ttl"


@lru_cache(maxsize=1)
def brick_ontology() -> Graph:
    """The vendored Brick 1.4 ontology."""
    return Graph().parse(BRICK_TTL)


def is_brick_class(iri: URIRef) -> bool:
    return (iri, RDF.type, OWL.Class) in brick_ontology()


def test_leak_sensor_and_shutoff_valve_are_known_kinds() -> None:
    assert "leak_sensor" in catalogue.DEVICE_KINDS
    assert "shutoff_valve" in catalogue.DEVICE_KINDS
    assert not catalogue.can_write("leak_sensor")
    assert catalogue.can_write("shutoff_valve")


def test_every_kind_maps_to_brick_or_to_an_extension_of_brick() -> None:
    extension = brick.extension_graph()
    for kind in catalogue.DEVICE_KINDS:
        point_class, equipment_class = brick.classes_of(kind)
        for cls in (point_class, equipment_class):
            if cls is None:
                continue
            if str(cls).startswith(str(brick.BRICK)):
                assert is_brick_class(cls), f"{kind}: {cls} is not a Brick 1.4 class"
            else:
                parents = list(extension.objects(cls, RDFS.subClassOf))
                assert parents, f"{kind}: {cls} has no parent"
                assert all(is_brick_class(p) for p in parents), f"{kind}: {cls} parents {parents}"


def _ancestors(cls: URIRef) -> set[URIRef]:
    graph = brick_ontology() + brick.extension_graph()
    seen: set[URIRef] = set()
    todo = [cls]
    while todo:
        for parent in graph.objects(todo.pop(), RDFS.subClassOf):
            if isinstance(parent, URIRef) and parent not in seen:
                seen.add(parent)
                todo.append(parent)
    return seen


def test_points_are_brick_points_and_equipment_is_brick_equipment() -> None:
    for kind in catalogue.DEVICE_KINDS:
        point_class, equipment_class = brick.classes_of(kind)
        assert point_class == brick.BRICK.Point or brick.BRICK.Point in _ancestors(
            point_class
        ), kind
        if equipment_class is not None:
            assert brick.BRICK.Equipment in _ancestors(equipment_class), kind


def test_safety_kinds_are_never_commands() -> None:
    commands = {
        brick.BRICK.Command,
        brick.BRICK.Valve_Command,
        brick.BRICK.Position_Command,
        brick.BRICK.On_Off_Command,
        brick.BRICK.Light_Command,
        brick.BRICK.Valve_Position_Command,
        brick.CHAIN.Lock_Command,
    }
    for kind in catalogue.SAFETY_KINDS:
        point_class, _ = brick.classes_of(kind)
        assert point_class not in commands, kind
