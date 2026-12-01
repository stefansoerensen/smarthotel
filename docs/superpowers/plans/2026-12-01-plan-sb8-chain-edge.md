# Smart Building — Plan SB8: Existing rooms with chAIn Edge

> Steps use checkbox (`- [ ]`) syntax. Tick them in the same commit as the work.

**Goal:** Existing rooms with a chAIn Edge Digitalizer (Stack 3) are measured, never controlled
(hub b63, ADR-0010). Status proposals, alarms and cleaning signals work as in new rooms.

### Task 1: Preset and protocol
- [x] Tests: a room type from the preset `chain_edge` has temperature, humidity, CO₂ and presence,
  protocol `chain_edge`, nothing writable; the catalogue lists the protocol; Hotel OS occupancy
  writes no set point and queues no command; a humidity alarm opens a ticket.
- [x] `preset` on room types (`standard`, `chain_edge`); form field "Vorlage".

### Task 2: Data from the Digitalizer
- [ ] How the Digitalizer reports (MQTT through the property gateway or its own uplink) once the
  hardware prototype exists (b65).

### Task 3: Verification
- [ ] Green CI; on Railway the preset is offered (signed in, by Stefan).
