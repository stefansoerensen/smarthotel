# Hotel OS coupling v2 — catalogue events (SB6, hub b62)

| File | Direction |
|---|---|
| `events-response.json` | Smart Building → Hotel OS, `GET /api/integrations/hotel-os/v2/events?property_code=<Hotel OS code>&after=<cursor>&limit=<1–500>` with `X-Api-Key` |

Event types use the names of the shared event catalogue (Schnittstellenmatrix):

| Type | Catalogue | Meaning |
|---|---|---|
| `room.status_changed` | E-15 | Status **proposal** from presence (`occupied_unexpected`, `no_presence_24h`, or `null` when it no longer applies). The Hotel OS decides. |
| `cleaning.task_created` | E-16 | Signal on departure whether the room was used; the Hotel OS creates the task. |
| `ticket.created` / `ticket.resolved` | E-19 / E-20 | Humidity, CO₂, leak alarm opened and closed. |
| `device.status_changed` | E-69 | Device health ok ↔ fault; gateway offline ↔ online. |
| `dataquality.rule_violated` | E-67 | A data point failed its commissioning test. |
| `energy.period_reported` | E-40 | Once per month: kWh, occupied nights, kWh per occupied night, cost of the previous month. |

The Hotel OS stores `next_cursor` and sends it as `after` next time; an empty page returns the
same cursor. v1 endpoints (faults, energy) stay until the Hotel OS switches. The Hotel OS
repository keeps a copy of this folder; change both together.
