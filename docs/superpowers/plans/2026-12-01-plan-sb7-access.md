# Smart Building — Plan SB7: Access

> Steps use checkbox (`- [ ]`) syntax. Tick them in the same commit as the work.

**Goal:** The Hotel OS decides who may enter; Smart Building issues and withdraws the room key at
the lock system (hub d45, b69, ADR-0013).

### Task 1: Lock API for the Hotel OS
- [x] Tests: the Hotel OS issues a key with reservation, room, holder and validity and gets id and
  a six-digit PIN (201); the same request returns the same key (200); a revoke clears holder and
  PIN and a second one answers 404; no or a wrong key answers 401, an unknown Hotel OS property
  404, an unknown room 422; another tenant does not see the keys.
- [x] Module `access`, table `access_keys`, simulated lock system behind `LockSystem`.
- [x] Tab "Zutritt": keys without holder or PIN, withdrawn ones on request.

### Task 2: Door events back to the Hotel OS
- [ ] Door opened, emergency opening and lock faults as catalogue events (after b34).

### Task 3: Verification
- [x] Green CI (4af7cf6, run 46649912017); on Railway `/api/properties/{code}/access-keys` answers
  401 without login, so the release with migration 0008 is serving. Lock API with key not called
  by the agent.
