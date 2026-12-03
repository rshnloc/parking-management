export type FloorType = 'BASEMENT' | 'GROUND' | 'ELEVATED' | 'ROOFTOP';

export type ZoneCategory =
  | 'GENERAL'
  | 'EXPRESS'
  | 'EV_HUB'
  | 'ACCESSIBLE'
  | 'TWO_WHEELER'
  | 'VIP_PASS'
  | 'OVERSIZE';

export type SlotType =
  | 'COMPACT'
  | 'STANDARD'
  | 'LARGE'
  | 'EV_CHARGING'
  | 'ACCESSIBLE'
  | 'MOTORCYCLE';

export type SlotStatus =
  | 'AVAILABLE'
  | 'OCCUPIED'
  | 'RESERVED'
  | 'MAINTENANCE'
  | 'FAULT';

export type VehicleCategory =
  | 'MOTORCYCLE'
  | 'COMPACT'
  | 'SEDAN'
  | 'SUV'
  | 'VAN'
  | 'EV'
  | 'ACCESSIBLE';

export type TicketStatus = 'ACTIVE' | 'COMPLETED' | 'CANCELLED' | 'LOST_SETTLED';

export type ReservationStatus = 'CONFIRMED' | 'CHECKED_IN' | 'CANCELLED' | 'EXPIRED';

export type PassTier = 'COMMUTER' | 'EV_PRIORITY' | 'FLEET' | 'ALL_ACCESS';

export type ChargerStatus = 'IDLE' | 'CHARGING' | 'THROTTLED' | 'OFFLINE';

export type GateDirection = 'ENTRY' | 'EXIT' | 'BI_DIRECTIONAL';

export type GateStatus = 'OPERATIONAL' | 'OPEN_OVERRIDE' | 'LOCKED' | 'FAULT';

export type MaintenancePriority = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

export type MaintenanceStatus = 'OPEN' | 'IN_PROGRESS' | 'RESOLVED';

export type AlertSeverity = 'INFO' | 'WARNING' | 'CRITICAL';

export interface EVChargerBrief {
  id: number;
  charger_code: string;
  connector_type: string;
  max_power_kw: number;
  allocated_power_kw: number;
  status: ChargerStatus;
  energy_delivered_kwh: number;
  session_kwh: number;
  current_soc_pct: number;
  target_soc_pct: number;
  temperature_c: number;
  active_ticket_code: string | null;
}

export interface ActiveTicketBrief {
  ticket_code: string;
  vehicle_tag: string;
  vehicle_category: VehicleCategory;
  entry_time: string;
  ev_kwh_consumed: number;
}

export interface SlotOut {
  id: number;
  floor_id: number;
  zone_id: number;
  slot_code: string;
  row_idx: number;
  col_idx: number;
  slot_type: SlotType;
  status: SlotStatus;
  sensor_health: number;
  sensor_online: boolean;
  has_ev_charger: boolean;
  is_covered: boolean;
  distance_to_elevator_m: number;
  distance_to_exit_m: number;
  last_occupied_at: string | null;
  notes: string | null;
  charger: EVChargerBrief | null;
  active_ticket: ActiveTicketBrief | null;
}

export interface ZoneSummaryOut {
  id: number;
  floor_id: number;
  code: string;
  name: string;
  category: ZoneCategory;
  grid_rows: number;
  grid_cols: number;
  elevator_proximity_score: number;
  exit_proximity_score: number;
  base_hourly_multiplier: number;
  total_slots: number;
  available_slots: number;
  occupied_slots: number;
  reserved_slots: number;
  maintenance_slots: number;
  slots: SlotOut[];
}

export interface FloorSummaryOut {
  id: number;
  code: string;
  name: string;
  level_order: number;
  floor_type: FloorType;
  height_clearance_cm: number;
  ev_power_budget_kw: number;
  ev_power_used_kw: number;
  lighting_mode: string;
  ventilation_level: string;
  elevator_count: number;
  ramp_access: string;
  is_active: boolean;
  total_slots: number;
  available_slots: number;
  occupied_slots: number;
  reserved_slots: number;
  maintenance_slots: number;
  fault_slots: number;
  ev_total_bays: number;
  ev_charging_bays: number;
  occupancy_pct: number;
}

export interface FloorDetailOut extends FloorSummaryOut {
  zones: ZoneSummaryOut[];
}

export interface GateOut {
  id: number;
  gate_code: string;
  name: string;
  direction: GateDirection;
  floor_id: number;
  status: GateStatus;
  lpr_camera_online: boolean;
  barrier_cycles: number;
  last_triggered_at: string | null;
}

export interface SlotRecommendation {
  slot_id: number;
  slot_code: string;
  floor_id: number;
  floor_code: string;
  zone_code: string;
  slot_type: SlotType;
  has_ev_charger: boolean;
  is_covered: boolean;
  distance_to_elevator_m: number;
  distance_to_exit_m: number;
  score: number;
  reasons: string[];
}

export interface FeeBreakdown {
  duration_minutes: number;
  billable_hours: number;
  hourly_rate: number;
  grace_applied: boolean;
  peak_applied: boolean;
  surge_applied: boolean;
  weekend_applied: boolean;
  occupancy_ratio: number;
  base_fee: number;
  surge_fee: number;
  ev_kwh_consumed: number;
  ev_energy_fee: number;
  discount_amount: number;
  daily_cap_applied: boolean;
  total_fee: number;
  currency: string;
}

export interface TicketOut {
  id: number;
  ticket_code: string;
  vehicle_tag: string;
  vehicle_category: VehicleCategory;
  slot_id: number;
  slot_code: string | null;
  floor_code: string | null;
  zone_code: string | null;
  entry_gate_id: number | null;
  exit_gate_id: number | null;
  pass_id: number | null;
  reservation_id: number | null;
  status: TicketStatus;
  entry_time: string;
  exit_time: string | null;
  duration_minutes: number;
  base_fee: number;
  surge_fee: number;
  ev_energy_fee: number;
  discount_amount: number;
  total_fee: number;
  ev_kwh_consumed: number;
  payment_method: string | null;
  is_simulated: boolean;
}

export interface CheckInResponse {
  ticket: TicketOut;
  recommendation: SlotRecommendation;
  gate_opened: string;
}

export interface CheckoutQuoteOut {
  ticket: TicketOut;
  breakdown: FeeBreakdown;
}

export interface ParkingPassOut {
  id: number;
  pass_code: string;
  tier: PassTier;
  vehicle_tag: string;
  vehicle_category: VehicleCategory;
  discount_pct: number;
  preferred_floor_id: number | null;
  is_active: boolean;
  valid_from: string;
  valid_until: string;
  monthly_entries: number;
}

export interface ReservationOut {
  id: number;
  reservation_code: string;
  vehicle_tag: string;
  vehicle_category: VehicleCategory;
  slot_id: number;
  slot_code: string | null;
  floor_id: number;
  floor_code: string | null;
  status: ReservationStatus;
  requires_ev: boolean;
  requires_accessible: boolean;
  start_time: string;
  end_time: string;
  checked_in_at: string | null;
  created_at: string;
  notes: string | null;
}

export interface EVChargerOut {
  id: number;
  slot_id: number;
  slot_code: string;
  floor_id: number;
  floor_code: string;
  charger_code: string;
  connector_type: string;
  max_power_kw: number;
  allocated_power_kw: number;
  status: ChargerStatus;
  energy_delivered_kwh: number;
  session_kwh: number;
  current_soc_pct: number;
  target_soc_pct: number;
  temperature_c: number;
  active_ticket_code: string | null;
}

export interface EVFloorLoadOut {
  floor_id: number;
  floor_code: string;
  floor_name: string;
  power_budget_kw: number;
  allocated_kw: number;
  utilization_pct: number;
  active_chargers: number;
  total_chargers: number;
}

export interface PricingRuleOut {
  id: number;
  rule_code: string;
  name: string;
  vehicle_category: VehicleCategory;
  hourly_rate: number;
  daily_max: number;
  grace_minutes: number;
  peak_multiplier: number;
  surge_multiplier: number;
  weekend_multiplier: number;
  ev_kwh_rate: number;
  is_active: boolean;
  updated_at: string;
}

export interface MaintenanceOut {
  id: number;
  work_order_code: string;
  target_type: string;
  floor_id: number;
  floor_code: string | null;
  slot_id: number | null;
  slot_code: string | null;
  gate_id: number | null;
  priority: MaintenancePriority;
  status: MaintenanceStatus;
  summary: string;
  resolution_notes: string | null;
  created_at: string;
  resolved_at: string | null;
}

export interface TelemetryEventOut {
  id: number;
  event_type: string;
  severity: AlertSeverity;
  floor_id: number | null;
  slot_id: number | null;
  gate_id: number | null;
  ticket_code: string | null;
  message: string;
  created_at: string;
}

export interface HourlyMetricPoint {
  hour_label: string;
  occupied: number;
  available: number;
  reserved: number;
  ev_charging: number;
  revenue: number;
  entries: number;
  exits: number;
}

export interface ForecastPoint {
  hour_label: string;
  predicted_occupancy_pct: number;
  confidence_low_pct: number;
  confidence_high_pct: number;
}

export interface FloorOccupancySlice {
  floor_id: number;
  floor_code: string;
  floor_name: string;
  total: number;
  occupied: number;
  available: number;
  reserved: number;
  maintenance: number;
  occupancy_pct: number;
}

export interface AnalyticsDashboardOut {
  facility_code: string;
  facility_name: string;
  total_slots: number;
  occupied_slots: number;
  available_slots: number;
  reserved_slots: number;
  maintenance_slots: number;
  fault_slots: number;
  occupancy_pct: number;
  surge_active: boolean;
  active_tickets_count: number;
  active_reservations_count: number;
  open_maintenance_count: number;
  ev_chargers_total: number;
  ev_chargers_active: number;
  ev_total_power_kw: number;
  today_revenue: number;
  avg_dwell_minutes: number;
  revenue_by_category: Record<string, number>;
  occupancy_by_floor: FloorOccupancySlice[];
  hourly_trend: HourlyMetricPoint[];
  occupancy_forecast: ForecastPoint[];
}

export interface SimulationStatusOut {
  running: boolean;
  tick_interval_seconds: number;
  ticks_executed: number;
  simulated_entries: number;
  simulated_exits: number;
  last_tick_at: string | null;
}

export type NavSection =
  | 'dashboard'
  | 'floormap'
  | 'gates'
  | 'reservations'
  | 'ev'
  | 'pricing'
  | 'maintenance';
