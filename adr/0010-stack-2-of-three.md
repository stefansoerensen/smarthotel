# ADR-0010: Smart Building is Stack 2 of three; "edge" here means the property gateway

Status: Accepted (2026-11-30). Hub d40, d43; docs x19 (working state of Stack 1, 29.11.2026).

## Context
The chAIn working state of 29.11.2026 splits the product into three stacks that talk only through
defined interfaces, in the direction hardware → SBM → BMS:

- **Stack 1 · BMS (chAIn)** — integration layer, shared data model, apps and agents for commercial
  and administration. The Hotel OS (`pms-clone`) belongs here. The BMS reads building information
  but never controls a device.
- **Stack 2 · SBM (Smart Building Management)** — vendor-neutral building control: access, climate,
  energy, maintenance, sensors. This repository.
- **Stack 3 · chAIn Edge** — a hardware "Digitalizer" per existing guest room that replaces the TV
  aerial socket, makes the coax cable IP-capable and provides WLAN, BLE and room sensors
  (temperature, humidity, CO₂, presence). It measures; it does not control heating, ventilation or
  light.

Our gateway container in `edge/` (ADR-0004, ADR-0006) was called "edge gateway". Next to a hardware
product named chAIn Edge that name is ambiguous.

## Decision
- This repository is Stack 2. Everything it exchanges with the Hotel OS is part of the SBM ↔ BMS
  interface (ADR-0007, ADR-0008, `contracts/hotel-os-v1/`); a v2 that follows the shared event
  catalogue (sensor room status, demand cleaning, consumption, faults; access rights inward) is
  hub b62.
- In prose, `edge/` is the **property gateway** (one software container per property). "chAIn Edge"
  always means the Stack 3 hardware. Code paths (`edge/`, `/edge/v1`, `edge_gateway`) stay as they
  are; renaming them would break deployed gateways for no gain.
- A chAIn Edge device is a measuring device source behind a property gateway: its data points are
  read only (hub b63). It adds no new control path.
- No camera, microphone or voice-assistant device kind is added to the catalogue (hub d43).

## Consequences
+ Repository roles are clear: control lives here, business logic in the Hotel OS, room hardware in
  Stack 3.
+ The read-only rule for safety systems (ADR-0003) is joined by a privacy rule for the room.
− Where access control lives is still open (hub b61): the key reconciliation is built in the Hotel
  OS today, while the working state puts access in Stack 2.
