# ADR-0013: Room keys — the Hotel OS decides, Smart Building issues

Status: Accepted (2026-12-01). Hub d45, b69, b34. Counterpart in pms-clone: its ADR-0013 (keys
reconciled from who is in house) stays; its ADR-0023 points the door-system connector here.

## Context
The Hotel OS already works out which keys must exist (one per in-house reservation and room,
withdrawn on check-out, move or changed departure) and calls a small lock API:
`POST {base}/api/v1/keys` → `{id, pin}`, `DELETE {base}/api/v1/keys/{id}` (404 counts as done).
d45 puts the lock vendor's protocol into Smart Building, the only place that talks to building
hardware.

## Decision
- Smart Building serves that same lock API per Hotel OS property:
  `{SB}/api/integrations/hotel-os/access/{hotel_os_code}/api/v1/keys`, authenticated with the inbox
  key as Bearer token. The Hotel OS points its door-system connector at it; no code changes there.
- New module `access` (depends on twin, devices, estate, platform; integration may use it):
  `access_keys` per room and stay. The same request again returns the same key (200), so retries
  are harmless. Revoking clears holder and PIN; the row stays for the record.
- The lock vendor sits behind `services/access/locks.LockSystem`; until one is chosen (b34) the
  simulated lock system issues a random six-digit PIN.
- The property's team sees keys without holder or PIN (`GET /api/properties/{code}/access-keys`,
  tab "Zutritt"). Events `access/key_issued` and `access/key_revoked` go to the outbox.

## Consequences
+ One place speaks a lock vendor's protocol; changing vendor touches one adapter.
+ The Hotel OS keeps the decision and the retry ladder it already has.
− The guest's name and PIN pass through Smart Building while a key is active.
− Door events (opened, emergency opening) are not reported back yet.
