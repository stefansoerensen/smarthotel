# Architecture

## Place in chAIn (ADR-0010)

chAIn has three stacks that meet only at defined interfaces, hardware → SBM → BMS. This repository
is **Stack 2 (SBM)**: it controls the building. **Stack 1 (BMS)**, which includes the Hotel OS, reads
building information but controls nothing. **Stack 3 (chAIn Edge)** is per-room hardware for existing
buildings that only measures and delivers through a property gateway. "Edge gateway" below means our
property gateway container, not chAIn Edge. No camera, microphone or voice-assistant kinds exist in
the room (hub d43).

## Two runtimes

```
          Hotel OS (pms-clone)                      Railway
        ┌───────────────────────┐  webhooks / API  ┌──────────────────────────────┐
        │ reservations, inbox   │◀───────────────▶│ Smart Building control plane │
        └───────────────────────┘     (SB3)        │ FastAPI + React + Postgres   │
                                                   └──────────────▲───────────────┘
                                                                  │ MQTT/HTTPS, outbound
                                                                  │ from the building (SB2)
                                                   ┌──────────────┴───────────────┐
                                                   │ Edge gateway (one per Haus)  │
                                                   │ local rules, buffer, commands│
                                                   └──┬──────────┬──────────┬─────┘
                                                      │ KNX/IP   │ BACnet   │ Modbus
                                                   room automation, HVAC, meters
                                                   (simulators until b32/a16/b08)
```

- The **cloud** owns configuration: tenants, properties, the device registry, room-type templates
  and twins (SB1), rules, energy data (SB4). It is the only place users and the Hotel OS talk to.
- The **edge** owns the field buses and the safety of the room in an outage: local rules keep
  working without the cloud, readings are buffered and delivered later, commands are acknowledged.
  Connections always go out from the building; nothing on the hotel network is exposed (ADR-0004).

## Modules of the control plane

```
platform → (nothing)            users, tenants (Mandanten), events + outbox
estate   → platform             properties (Häuser)
devices  → estate, platform     gateways, devices, device catalogue
twin     → devices, estate, platform   room types, rooms, twin points, rollout, simulator
edge     → twin, devices, estate, platform   commands to gateways
energy   → twin, estate, platform   consumption per interval and per night
integration → energy, edge, twin, devices, estate, platform   Hotel OS link, occupancy, faults
```

Enforced by `backend/tests/architecture/test_module_boundaries.py`. Nothing depends on
`integration`.

## Digital twin (SB1, ADR-0005)

A room type is a template of data points. Rolling it out to rooms creates, per room, one device in
the registry (`<room>-<KEY>`, location = room) and one twin point linked to it. Twin points hold the
last value, its time and its source (`manual`, `simulator`, later `edge`). Writable points are set
points, valves, lights and other actuators; sensors and safety kinds are read only. The simulator
(`services/twin/simulator.py`) is a pure function advanced by `POST …/simulator/step`.

## Request flow

Route handler → service functions (never commit) → `session.commit()` in the handler. Services
raise `DomainError`/`NotFoundError`/`ConflictError`/`AuthError`; `api/errors.py` maps them to
`{"detail", "code", "details"}`.

Tenancy: `api/deps.get_scoped_property` loads the property in the path with the user's tenant
scope; an operator asking for another tenant's property gets 404.

## Events

Every state change emits an event into `outbox_events` in the same transaction:

| Topic | Types | Entity code |
|---|---|---|
| `tenant` | `created`, `changed` | tenant code |
| `property` | `created`, `changed` | property code |
| `gateway` | `registered` | `<property>/<gateway>` |
| `device` | `registered`, `changed`, `retired` | `<property>/<device>` |
| `room_type` | `created`, `changed` | `<property>/<room type>` |
| `room` | `created`, `mode_changed` | `<property>/<room>` |

SB0 records events only. A worker delivering them (webhooks, the Hotel OS) arrives with SB3.

## Safety systems

Device kinds of fire protection and life safety (`fire_alarm`, `smoke_detector`,
`smoke_extraction`, `sprinkler`, `emergency_light`, `evacuation`) are always registered with
`controllable = false`. Registering or patching them as controllable fails with
`device.safety_read_only`; changing a device's kind to a safety kind drops control. ADR-0003.

## Edge gateway (SB2, ADR-0004, ADR-0006)

```
gateway (edge/)                                    control plane (/edge/v1, gateway token)
  every tick:                                         hello      → devices, rooms, points
    bus.advance → rules (controller, window, frost)   readings   → twin points, newer only
    read devices → SQLite buffer                      heartbeat  → gateway online, device health
    flush buffer ─────────────────────────────────▶   commands   → pending, handed out once
    heartbeat, commands, ack ◀──────────────────────  ack        → done / failed / refused
```

- A write to a point whose device sits behind a gateway becomes a **command** and a **desired**
  value; the reading that confirms it clears the desired value.
- Rooms behind a gateway are not advanced by the cloud simulator and their window/presence cannot
  be toggled there; the edge owns them.
- Commands exist only for controllable devices; the gateway refuses others again (ADR-0003).
- Gateway status: `provisioned` before the first heartbeat, then `online` / `offline` (no contact for
  two minutes).

## Hotel OS coupling (SB3, ADR-0007)

```
Hotel OS (pms-clone)                         Smart Building
  webhook Reservation ──── ?token= ─────▶   sync property: read InHouse + arrivals today
  GET /api/reservations ◀─── service user    → room occupancy (vacant / arriving / occupied)
                                             → mode (eco / preheat / comfort) → set point on change
  inbox ──── X-Api-Key ─────────────────▶   GET /api/integrations/hotel-os/v1/faults
```

A mode change emits `room/mode_changed` and writes the mode's set point (a command behind a
gateway). Faults: occupied or arriving room 2 K below its set point (`Today`), gateway offline
(`Today`), device fault (`Attention`).

## Energy (SB4, ADR-0008)

Meter points keep every value in `meter_readings`; the Hotel OS sync keeps `occupancy_periods`.
Consumption = positive deltas attributed to the interval of the later reading; days and 15-minute
buckets in local time; a night runs 12:00–12:00 and is occupied when a stay covers its midnight.
The Hotel OS live P&L reads one night per call from `/api/integrations/hotel-os/v1/energy`.

## Operations (SB5)

- **Users:** admins manage users (`/api/users`); operators belong to one tenant and see its users.
  The last active admin cannot be deactivated or demoted. Everyone changes their own password.
- **Bus addresses** come from a pasted or uploaded list (`code;address` or an ETS group address
  export); KNX addresses are checked. Preview first, then apply.
- **Background jobs (ADR-0009):** the lifespan starts `app.workers.jobs.run_forever`; every minute,
  under a Postgres advisory lock, it syncs each enabled Hotel OS link older than
  `HOTEL_OS_SYNC_MINUTES`.
- **Overview** per property: rooms by occupancy and mode, average temperature of occupied rooms,
  faults, gateways, kWh yesterday, open commands.

## Semantics and signals (SB6, ADR-0011)

- **Brick model.** `GET /api/properties/{code}/brick` describes building, floors, guest rooms,
  equipment and points in Brick 1.4 plus a small chAIn extension. Postgres stays the record; the
  model is generated on request and checked against Brick's SHACL shapes in tests.
- **Room observations.** After every gateway reading, simulator change and job round,
  `services/twin/observe.py` applies deterministic rules: presence sets `sensed`; a vacant room
  with presence or an occupied room without presence for 24 h becomes a `status_proposal`
  (event `room.status_changed`, E-15); humidity > 70 %, CO₂ > 1 500 ppm and a leak open one
  `ticket.created` (E-19) and close it with `ticket.resolved` (E-20); a leak sets every shut-off
  valve of the room to 0 (a command when it sits behind a gateway). The Hotel OS decides; the
  platform only proposes.
- **Signals to the Hotel OS (ADR-0012).** A departure emits `cleaning.task_created` (E-16) with
  whether the room was used; device health ok ↔ fault and gateways going offline (job round) or
  back online emit `device.status_changed` (E-69); the first job round of a month emits
  `energy.period_reported` (E-40) for the previous month. The Hotel OS pulls all catalogue events from
  `/api/integrations/hotel-os/v2/events` with a cursor.

## Access (SB7, ADR-0013)

The Hotel OS decides who may enter and calls the lock API Smart Building serves per Hotel OS
property; module `access` stores the key and talks to the lock system through `LockSystem`
(simulator until a vendor is chosen). Holder and PIN are cleared when a key is withdrawn.
Module order: access → twin, devices, estate, platform; integration may use access.
