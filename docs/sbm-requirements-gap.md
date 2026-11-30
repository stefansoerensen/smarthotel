# SBM requirements against what is built

Source: requirements catalogue Stack 2 (sheet "SBM Gebäudetechnik", 60 rows) and event catalogue
(80 events, E-01 … E-80) of the shared interface matrix, working state 30.11.2026 (hub x20).
Compared with SB0–SB5 (commit cfcc899). "Built" means built and tested against simulators, never
live (hub d19/d36).

Legend: **built** · **partly** (piece exists, gap named) · **open** (software, not started) ·
**construction** (building or procurement task, not software; goes to hub b32) ·
**elsewhere** (lives in another stack today).

## 1. Requirements

| ID | Topic | State | Note |
|---|---|---|---|
| IT-201 | Vendor-neutral data bus, semantic model (Brick or Haystack) | partly | Own device catalogue and room templates; no Brick/Haystack mapping. BACnet/MQTT only simulated. |
| IT-202 | Local autonomy during outages, resync afterwards | partly | Property gateway keeps room rules and buffers readings (ADR-0006). Access and safety functions are not on the gateway. No "emergency mode" status to the BMS. |
| IT-203 | Address key house–floor–room–trade–plant–point; room id = unit id in BMS | partly | Entity codes `<property>/<code>`, room ↔ Hotel OS unit by name (ADR-0007). No trade/plant levels. |
| IT-204 | Segmentation, encryption, roles, patching | partly | Gateway token (SHA-256), TLS, outbound only, admin/operator roles. No BACnet/SC, no patch status. |
| IT-205 | BIM/IFC/COBie as twin | open | Twin is template based (ADR-0005); no IFC import. |
| HT-201 | Time series ≥ 3 years, API | partly | Meter readings and occupancy periods stored with API; other data points keep only their latest value. |
| HT-202–206, GB-201 | Digital key, PIN/card, emergency opening, door log, staff access | elsewhere | Key reconciliation and lock adapter are in the Hotel OS (pms-clone ADR-0013). Placement open: hub b61. |
| HT-207 | Set point from occupancy state | built | SB3: eco / preheat / comfort from Hotel OS occupancy. State "blocked (OOO/OOS)" not used yet. |
| HT-208 | Pre-conditioning before arrival, setback after check-out | built | Preheat on arrival day, eco after departure. Trigger is the stay, not E-06. |
| HT-209 | Presence without image or sound | partly | Kind `presence_sensor` exists; presence does not yet feed the room state. |
| HT-210 | Window contact switches heating off | built | Local rule on the gateway and in the simulator. |
| HT-211 | Temperature, humidity, CO₂ per room; humidity alarm | partly | Kinds exist; no threshold alarm. |
| HT-212 | All-off on leaving, sun protection when unoccupied | open | |
| HT-213 | Few labelled buttons, app never required | construction | Nothing in software requires an app. |
| HT-214 | Emergency call in accessible bathroom → E-09 | open | |
| HT-215–216 | CO₂/presence-led ventilation, filter pressure → E-21 | open | |
| HT-217–218 | Heat/cold monitoring, hot-water hygiene log | open | |
| HT-219 | Leak sensors with shut-off per riser | open | No leak kind in the catalogue. |
| HT-220–222, HT-225 | Sub-meters (water, departments, floors), PV, monthly KPIs → E-40 | partly | SB4: meters, kWh and cost per night and occupied room. Missing: M-Bus, department/floor allocation, water and PV media, CO₂ figures, monthly report as E-40. |
| HT-223–224 | Battery, load management, OCPP charge points → E-13/E-14 | open | |
| HT-226 | GEG compliance in planning | construction | |
| HT-227 | Fire alarm read only; control only via certified fire control | built | ADR-0003, double check cloud and gateway. ESPA 4.4.4 not implemented. |
| HT-228 | Guest alarm push, occupancy list for fire brigade | open | Occupancy is known per room (SB3); no export. |
| HT-229, HT-232 | Central battery test, UPS status → E-21/E-69 | partly | Device health ok/fault and gateway online/offline exist; not published as E-69. |
| HT-230 | Video only outside and in entrances | construction | No camera kind in the catalogue (ADR-0010). |
| HT-231 | Door/technical room tamper alarm | open | `door_contact` exists; no alarm rule. |
| HT-233–234 | Lift monitoring → E-19, floor release by key | open | |
| HT-235 | Prioritise and route all faults with location → E-19 | partly | Faults with severity Blocker/Today/Attention and room go to the Hotel OS inbox (ADR-0007); not named `ticket.created`, target app Technical. |
| HT-236–237 | Condition monitoring, digital inspection book → E-21/E-41 | open | |
| HT-238 | Plug-in modules, automatic re-registration → E-22 | open | Bus address import (SB5) is manual. |
| HT-239 | Occupied/free/entered from presence, door, key as status proposal → E-15 | open | Main gap towards the BMS. |
| HT-240 | Usage signals for cleaning → E-16 | open | |
| HT-241, HT-248–250, GB-203 | Robotics interfaces, fleet (VDA 5050), safety | open / construction | |
| HT-242–243 | Control centre across houses, alarm chains, response times → E-09/E-64 | partly | Overview per property (SB5) across tenants; no alarm chain or acknowledgement. |
| HT-244 | No cameras or microphones in rooms | built | Catalogue has no such kinds (ADR-0010). |
| HT-245 | Privacy review before new sensors | construction | Process rule. |
| HT-246 | Point-to-point test of every data point incl. transfer → E-67 | open | |
| HT-247 | Prototype room | construction | |
| IT-206–207, GB-202 | WLAN per room, PoE cabling, technical rooms | construction | |

Summary of 60 rows: built 5, partly 13 rows (some grouped), elsewhere 6, open about 25,
construction about 11.

## 2. Events at the SBM ↔ BMS boundary

| Event | Direction | Today in smarthotel |
|---|---|---|
| E-01/02/03 reservation.*, E-42 checked_in, E-08 checkout, E-44 unit_assigned | BMS → SBM | Read as stays via pull and webhook (ADR-0007); not consumed as named events. |
| E-06 precheckin.completed | BMS → SBM | Not used; preheat is triggered by the arrival date. |
| E-07 key.requested, E-68 access.permission_changed | BMS → SBM | Not here (hub b61). |
| E-13/E-14 ancillary.* | BMS ↔ SBM | Not built (charge points). |
| E-15 room.status_changed | SBM → BMS (proposal) | Not built. |
| E-16 cleaning.task_created | SBM → BMS (signals) | Not built. |
| E-19 ticket.created | SBM → BMS | Faults endpoint for the inbox (different shape). |
| E-21 maintenance.due, E-22 asset.replaced | SBM → BMS | Not built. |
| E-40 energy.period_reported | SBM → BMS | Energy per night endpoint (ADR-0008); no monthly report. |
| E-67 dataquality.rule_violated | SBM → BMS | Not built. |
| E-69 device.status_changed | SBM → BMS | Health and gateway status exist internally; not published. |

Next step (hub b62): contract v2 that names these events, starting with E-15, E-16, E-19, E-40 and
E-69, while the v1 endpoints stay for the Hotel OS until it switches.
