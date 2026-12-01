# ADR-0012: Hotel OS coupling v2 — a pull feed of catalogue events

Status: Accepted (2026-12-01). Hub b62; event catalogue in the Schnittstellenmatrix (hub x20).
Extends ADR-0007; v1 endpoints stay.

## Context
The shared event catalogue names what Smart Building tells the BMS: E-15 `room.status_changed`,
E-16 `cleaning.task_created`, E-19/E-20 `ticket.created`/`ticket.resolved`, E-67
`dataquality.rule_violated`, E-69 `device.status_changed`. v1 (ADR-0007) offers snapshots (faults,
energy per night) that the Hotel OS pulls. Change signals need order and must not get lost while
the Hotel OS is down; the cloud must not assume the Hotel OS is reachable either.

## Decision
- The events are written to the transactional outbox in the transaction that changed the data,
  under topics that match the catalogue names (`room/status_changed`, `cleaning/task_created`, …;
  gateways publish `gateway/status_changed`, served as `device.status_changed`). Every payload
  carries `catalogue_id` and, where a room is concerned, `unit_name`.
- `GET /api/integrations/hotel-os/v2/events?property_code=&after=&limit=` serves them by Hotel OS
  property code, oldest first, with the inbox key. The cursor is opaque (`<µs>-<id>`); an empty
  page returns the cursor that was given. The Hotel OS stores it: at-least-once, in order, without
  a push channel or a second secret.
- Smart Building proposes, the Hotel OS decides: E-15 is a status proposal, E-16 a usage signal
  for the housekeeping task the Hotel OS creates.

## Consequences
+ No signal is lost while the Hotel OS is offline; the outbox already keeps the order.
+ Same key and same lookup as v1, so pms-clone needs only one more poller (hub b57).
− Polling adds latency up to the poll interval; a leak still reaches the Hotel OS within that time.
  A push channel can be added later on top of the same outbox.
