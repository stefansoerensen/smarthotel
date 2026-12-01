/** All shared types of the frontend. Other files import them from here. */

export interface Page<T> {
  items: T[];
  total: number;
}

export interface ApiError {
  status: number;
  code: string | null;
  message: string;
}

export interface User {
  username: string;
  role: "admin" | "operator";
  tenant_code: string | null;
}

export interface Tenant {
  code: string;
  name: string;
  is_active: boolean;
}

export interface TenantInput {
  code: string;
  name: string;
}

export interface TenantPatch {
  name: string;
}

export interface Property {
  code: string;
  tenant_code: string;
  name: string;
  time_zone: string;
  street: string | null;
  postal_code: string | null;
  city: string | null;
  country_code: string;
}

export interface PropertyInput {
  tenant_code: string;
  code: string;
  name: string;
  city?: string;
}

export interface PropertyPatch {
  name: string;
  street: string | null;
  postal_code: string | null;
  city: string | null;
}

export interface DevicePatch {
  kind: string;
  protocol: string;
  location: string;
  name: string;
}

export interface Device {
  code: string;
  name: string;
  kind: string;
  protocol: string;
  address: string | null;
  location: string | null;
  gateway_code: string | null;
  controllable: boolean;
  safety: boolean;
  status: string;
  health: "ok" | "fault" | "unknown";
  last_seen_at: string | null;
}

export interface Gateway {
  code: string;
  name: string;
  status: "provisioned" | "online" | "offline" | "retired";
  last_seen_at: string | null;
  has_token: boolean;
}

export interface GatewayToken {
  gateway_code: string;
  token: string;
}

export interface DeviceInput {
  code: string;
  name: string;
  kind: string;
  protocol: string;
  address?: string;
  location?: string;
}

export interface DeviceKind {
  kind: string;
  label: string;
  safety: boolean;
  /** False for sensors and safety devices: the platform never sets them. */
  writable: boolean;
}

export interface Catalogue {
  kinds: DeviceKind[];
  protocols: Record<string, string>;
}

export interface TemplatePoint {
  key: string;
  label: string;
  kind: string;
  protocol: string;
  unit: string | null;
  writable: boolean;
}

export interface RoomType {
  code: string;
  name: string;
  description: string | null;
  points: TemplatePoint[];
}

export type RoomTypePreset = "standard" | "chain_edge";

export interface RoomTypeInput {
  code: string;
  name: string;
  standard_points?: boolean;
  preset?: RoomTypePreset;
}

export interface PointInput {
  key: string;
  label: string;
  kind: string;
  protocol: string;
  unit?: string;
  writable: boolean;
}

export interface RolloutInput {
  room_type_code: string;
  room_codes: string[];
  floor?: string;
  gateway_code?: string;
}

export interface RolloutResult {
  rooms_created: number;
  rooms_unchanged: number;
  devices_created: number;
  conflicts: string[];
}

export interface RoomPoint {
  key: string;
  label: string;
  kind: string;
  unit: string | null;
  writable: boolean;
  device_code: string | null;
  value: number | null;
  value_at: string | null;
  source: string | null;
  desired: number | null;
  desired_at: string | null;
  commissioning?: "passed" | "failed" | null;
  commissioning_note?: string | null;
  commissioned_at?: string | null;
  commissioned_by?: string | null;
}

export type StatusProposal = "occupied_unexpected" | "no_presence_24h";
export type AlarmName = "humidity" | "co2" | "leak";

export interface Room {
  code: string;
  name: string;
  floor: string | null;
  room_type_code: string | null;
  gateway_code: string | null;
  occupancy: "vacant" | "arriving" | "occupied" | null;
  mode: "eco" | "preheat" | "comfort" | null;
  reservation_code: string | null;
  sensed?: "present" | "absent" | null;
  presence_seen_at?: string | null;
  status_proposal?: StatusProposal | null;
  alarms?: string[];
  points: RoomPoint[];
}

export interface SimulatorRoomInput {
  window?: boolean;
  presence?: boolean;
  values?: Record<string, number>;
}

export interface CommissioningInput {
  result: "passed" | "failed";
  note?: string;
}

export interface CommissioningCount {
  total: number;
  passed: number;
  failed: number;
  open: number;
}

export interface CommissioningRoom extends CommissioningCount {
  room_code: string;
}

export interface CommissioningSummary extends CommissioningCount {
  rooms: CommissioningRoom[];
}

export interface HotelOsLink {
  hotel_os_property_code: string | null;
  enabled: boolean;
  comfort_setpoint: number;
  eco_setpoint: number;
  energy_price_eur_per_kwh: string | null;
  last_sync_at: string | null;
  last_sync_error: string | null;
  configured: boolean;
}

export interface HotelOsLinkInput {
  hotel_os_property_code: string;
  enabled: boolean;
  comfort_setpoint: number;
  eco_setpoint: number;
  energy_price_eur_per_kwh?: string | null;
}

export interface SyncResult {
  rooms_changed: number;
  unmatched_units: string[];
}

export interface Fault {
  kind: string;
  severity: "Blocker" | "Today" | "Attention";
  message: string;
  unit_name: string | null;
  since: string | null;
}

export interface EnergyBucket {
  start: string;
  kwh: number;
}

export interface EnergySeries {
  resolution: "15min" | "day";
  buckets: EnergyBucket[];
  rooms: { room_code: string; kwh: number }[];
  total_kwh: number;
}

export interface EnergyNight {
  date: string;
  room_code: string;
  occupied: boolean;
  reservation_code: string | null;
  kwh: number;
}

export interface EnergyNights {
  nights: EnergyNight[];
  summary: {
    occupied_nights: number;
    kwh_occupied: number;
    kwh_vacant: number;
    kwh_per_occupied_night: number | null;
    price_eur_per_kwh: string | null;
    cost_per_occupied_night_eur: string | null;
  };
}

export interface UserEntry {
  username: string;
  role: "admin" | "operator";
  tenant_code: string | null;
  is_active: boolean;
}

export interface UserInput {
  username: string;
  password: string;
  role: "admin" | "operator";
  tenant_code?: string;
}

export interface UserPatch {
  password?: string;
  is_active?: boolean;
}

export interface AddressImport {
  applied: boolean;
  changes: { line: number; device_code: string; old: string | null; new: string }[];
  errors: { line: number; message: string }[];
}

export interface Command {
  id: string;
  device_code: string;
  point_key: string;
  value: number;
  status: "pending" | "sent" | "done" | "failed" | "refused";
  created_at: string;
  sent_at: string | null;
  acked_at: string | null;
  detail: string | null;
}

export interface Overview {
  rooms: { total: number; occupied: number; arriving: number; vacant: number; unknown: number };
  modes: { comfort: number; preheat: number; eco: number };
  avg_temperature_occupied: number | null;
  faults: { total: number; blocker: number; today: number; attention: number };
  gateways: { total: number; online: number; offline: number; never: number };
  kwh_yesterday: number;
  pending_commands: number;
}

/** A room key the Hotel OS issued through Smart Building (SB7); no holder, no PIN. */
export interface AccessKey {
  id: string;
  room_code: string;
  reservation_code: string;
  valid_from: string;
  valid_until: string;
  lock_system: string;
  status: "active" | "revoked";
  revoked_at: string | null;
}

export interface AccessKeyPage {
  items: AccessKey[];
  total: number;
}
