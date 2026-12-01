# Smart Building — Plan SB6: Semantics and signals

> Steps use checkbox (`- [ ]`) syntax. Tick them in the same commit as the work.

**Goal:** The building speaks the shared language of chAIn. The twin is published as a Brick model,
rooms report what the sensors see (status proposal, usage, alarms) in the names of the shared event
catalogue, a leak shuts its valve, and commissioning tests every data point.

**Hub:** d44 (Brick), b66, b67, b62; requirements HT-211, HT-219, HT-232, HT-235, HT-239,
HT-240, HT-246, IT-201, IT-203 (docs/sbm-requirements-gap.md). Still simulators only (d19).

### Task 1: Brick model of the twin (ADR-0011)
- [x] Tests: every device kind maps to a Brick 1.4 class or to a class of the chAIn extension that
  is a subclass of one; the export of a rolled-out property uses only classes and relations that
  Brick 1.4 defines; rooms are guest rooms on their floor with the Hotel OS unit; points carry their
  timeseries id `<property>/<room>/<key>`; safety points are marked read only; another tenant gets
  404.
- [x] Device kinds `leak_sensor` (measured) and `shutoff_valve` (writable).
- [x] `GET /api/properties/{code}/brick` (Turtle); Brick 1.4 vendored for tests only.

### Task 2: Room observations
- [x] Tests: presence marks the room present and remembers when; a room the Hotel OS calls vacant
  with presence becomes a status proposal (E-15 `room.status_changed`); humidity above 70 %, CO₂
  above 1 500 ppm and a leak open an alarm once (E-19 `ticket.created`) and close it when the value
  is back; a leak closes the room's shut-off valve (a command behind a gateway); readings from the
  gateway and from the simulator are observed the same way.

### Task 3: Signals to the Hotel OS (contract v2)
- [x] Tests: a departure produces a cleaning signal with whether the room was used (E-16
  `cleaning.task_created`); a device whose health changes and a gateway that goes offline produce
  E-69 `device.status_changed`; `GET /api/integrations/hotel-os/v2/events` returns these events in
  order with a cursor, only for the property asked, only with the inbox key.

### Task 4: Commissioning (HT-246)
- [x] Tests: each point of a room can be marked passed or failed with a note; a failure produces
  E-67 `dataquality.rule_violated`; the property summary counts tested, passed and failed points.

### Task 5: Frontend
- [x] Brick download, alarms and status proposal on the room tiles, tab "Inbetriebnahme".

### Task 6: Verification
- [x] Green CI (f032810, run 46632672701); on Railway `/api/health` ok, `/api/properties/{code}/brick`
  answers 401 without login and `/api/integrations/hotel-os/v2/events` 401 without key, so the SB6
  release with migrations 0006/0007 is serving. Pages with login: still to be checked by Stefan.
