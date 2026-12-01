# ADR-0011: The twin is published as a Brick model; Postgres stays the record

Status: Accepted (2026-12-01). Hub d44 (Brick, Stefan), b67 (how), requirement IT-201/IT-203.

## Context
The shared data bus of chAIn needs one semantic model (IT-201: Brick or Project Haystack). Stefan
chose Brick (d44). Brick is an RDF ontology with SHACL shapes; it is converging with RealEstateCore
and lays itself on the still unpublished ASHRAE 223. Haystack is more common in field devices.
Our twin already knows what every point means, because points are created from room types
(ADR-0005) rather than guessed from point names.

## Decision
- Postgres remains the system of record. `services/twin/brick.py` builds a Brick 1.4 model from it
  on request (`GET /api/properties/{code}/brick`, Turtle). No graph database.
- Each device kind maps to a Brick point class and, where Brick has one, an equipment class.
  Points sit on their equipment (`isPointOf`); a bare sensor is a point of its room. Equipment is
  located in its room or the building.
- Hotel terms Brick 1.4 lacks live in a small extension (`urn:chain:sbm:`): guest room, window and
  door contact, door lock and lock command, fire alarm, smoke extraction, sprinkler and emergency
  lighting states. Every extension class is a subclass of a Brick class. Datatype properties carry
  the Hotel OS unit (IT-203), occupancy, writable, safety read only, protocol, bus address, gateway.
- Every point carries `ref:hasExternalReference` with timeseries id `<property>/<room>/<key>`
  (outside rooms `<property>/<device>`), which the platform's APIs understand.
- Tests check the export against the vendored Brick 1.4 ontology: only defined classes and
  relations, and Brick's SHACL shapes pass. Moving to Brick 1.5 means replacing that file.
- Haystack is an import format only (later, when a vendor delivers it).

## Consequences
+ Any Brick tool (analytics, FDD, AI agents) can read a property without knowing our tables.
+ The tender can demand point lists in the same model (hub b68).
− The extension must be kept small and aligned when Brick 1.5 brings RealEstateCore spaces.
− The SHACL check takes about 40 s in CI.
