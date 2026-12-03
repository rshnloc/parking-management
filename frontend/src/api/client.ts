import type {
  AnalyticsDashboardOut,
  CheckInResponse,
  CheckoutQuoteOut,
  EVChargerOut,
  EVFloorLoadOut,
  FeeBreakdown,
  FloorDetailOut,
  FloorSummaryOut,
  GateOut,
  MaintenanceOut,
  MaintenancePriority,
  MaintenanceStatus,
  ParkingPassOut,
  PassTier,
  PricingRuleOut,
  ReservationOut,
  SimulationStatusOut,
  SlotOut,
  SlotRecommendation,
  SlotStatus,
  TelemetryEventOut,
  TicketOut,
  TicketStatus,
  VehicleCategory,
} from '../types/parking';

export class ApiError extends Error {
  status: number;
  errorCode: string;

  constructor(message: string, status: number, errorCode = 'API_ERROR') {
    super(message);
    this.status = status;
    this.errorCode = errorCode;
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const res = await fetch(path, {
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
    ...options,
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    let errorCode = 'HTTP_ERROR';
    try {
      const body = await res.json();
      if (body?.message) message = body.message;
      else if (body?.detail) {
        message = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail);
      }
      if (body?.error_code) errorCode = body.error_code;
    } catch {
      // keep fallback message
    }
    throw new ApiError(message, res.status, errorCode);
  }

  return res.json() as Promise<T>;
}

export const api = {
  // Facility
  getFloors: () => request<FloorSummaryOut[]>('/api/floors'),
  getFloorDetail: (floorId: number) => request<FloorDetailOut>(`/api/floors/${floorId}`),
  updateFloorEnvironment: (
    floorId: number,
    payload: {
      lighting_mode?: string;
      ventilation_level?: string;
      ev_power_budget_kw?: number;
      is_active?: boolean;
    },
  ) =>
    request<FloorSummaryOut>(`/api/floors/${floorId}/environment`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  getSlots: (params?: { floor_id?: number; status?: SlotStatus; ev_only?: boolean }) => {
    const qs = new URLSearchParams();
    if (params?.floor_id !== undefined) qs.set('floor_id', String(params.floor_id));
    if (params?.status) qs.set('status', params.status);
    if (params?.ev_only) qs.set('ev_only', 'true');
    const query = qs.toString();
    return request<SlotOut[]>(`/api/slots${query ? `?${query}` : ''}`);
  },
  updateSlotStatus: (slotId: number, status: SlotStatus, notes?: string) =>
    request<SlotOut>(`/api/slots/${slotId}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ status, notes }),
    }),

  getGates: () => request<GateOut[]>('/api/gates'),
  triggerGateAction: (gateId: number, action: string, reason?: string) =>
    request<GateOut>(`/api/gates/${gateId}/action`, {
      method: 'POST',
      body: JSON.stringify({ action, reason }),
    }),

  // Parking Operations
  recommendSlots: (
    payload: {
      vehicle_category: VehicleCategory;
      preferred_floor_id?: number | null;
      prefer_near_elevator: boolean;
      prefer_near_exit: boolean;
      needs_ev_charger: boolean;
      needs_covered: boolean;
    },
    limit = 5,
  ) =>
    request<SlotRecommendation[]>(`/api/parking/recommend?limit=${limit}`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  checkInVehicle: (payload: {
    vehicle_tag: string;
    vehicle_category: VehicleCategory;
    entry_gate_code?: string;
    preferred_floor_id?: number | null;
    slot_id?: number | null;
    prefer_near_elevator?: boolean;
    prefer_near_exit?: boolean;
    needs_ev_charger?: boolean;
    needs_covered?: boolean;
    start_ev_charging?: boolean;
    pass_code?: string | null;
    reservation_code?: string | null;
  }) =>
    request<CheckInResponse>('/api/parking/check-in', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getTickets: (params?: { status?: TicketStatus; search?: string; limit?: number }) => {
    const qs = new URLSearchParams();
    if (params?.status) qs.set('status', params.status);
    if (params?.search) qs.set('search', params.search);
    if (params?.limit) qs.set('limit', String(params.limit));
    const query = qs.toString();
    return request<TicketOut[]>(`/api/parking/tickets${query ? `?${query}` : ''}`);
  },

  getCheckoutQuote: (ticketCode: string, lostTicket = false) =>
    request<CheckoutQuoteOut>(
      `/api/parking/tickets/${encodeURIComponent(ticketCode)}/quote?lost_ticket=${lostTicket}`,
    ),

  checkoutVehicle: (
    ticketCode: string,
    payload: { exit_gate_code: string; payment_method: string; lost_ticket: boolean },
  ) =>
    request<CheckoutQuoteOut>(
      `/api/parking/tickets/${encodeURIComponent(ticketCode)}/checkout`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
    ),

  relocateTicket: (ticketCode: string, targetSlotId: number, reason?: string) =>
    request<TicketOut>(`/api/parking/tickets/${encodeURIComponent(ticketCode)}/relocate`, {
      method: 'POST',
      body: JSON.stringify({ target_slot_id: targetSlotId, reason }),
    }),

  // Passes
  getPasses: () => request<ParkingPassOut[]>('/api/passes'),
  createPass: (payload: {
    tier: PassTier;
    vehicle_tag: string;
    vehicle_category: VehicleCategory;
    discount_pct?: number;
    preferred_floor_id?: number | null;
    valid_days?: number;
  }) =>
    request<ParkingPassOut>('/api/passes', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  togglePass: (passId: number) =>
    request<ParkingPassOut>(`/api/passes/${passId}/toggle`, { method: 'POST' }),

  // Reservations
  getReservations: () => request<ReservationOut[]>('/api/reservations'),
  createReservation: (payload: {
    vehicle_tag: string;
    vehicle_category: VehicleCategory;
    preferred_floor_id?: number | null;
    slot_id?: number | null;
    requires_ev: boolean;
    requires_accessible: boolean;
    duration_hours: number;
    notes?: string;
  }) =>
    request<ReservationOut>('/api/reservations', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  cancelReservation: (code: string) =>
    request<ReservationOut>(`/api/reservations/${encodeURIComponent(code)}/cancel`, {
      method: 'POST',
    }),
  checkInReservation: (code: string, gateCode = 'GATE-IN-N') =>
    request<CheckInResponse>(
      `/api/reservations/${encodeURIComponent(code)}/check-in?entry_gate_code=${encodeURIComponent(gateCode)}`,
      { method: 'POST' },
    ),
  expireStaleReservations: () =>
    request<{ expired_count: number }>('/api/reservations/expire-stale', { method: 'POST' }),

  // EV Chargers
  getEvChargers: (floorId?: number) =>
    request<EVChargerOut[]>(`/api/ev/chargers${floorId ? `?floor_id=${floorId}` : ''}`),
  getEvLoads: () => request<EVFloorLoadOut[]>('/api/ev/loads'),
  startEvCharger: (chargerId: number, targetSoc = 90, requestedKw?: number) =>
    request<EVChargerOut>(`/api/ev/chargers/${chargerId}/start`, {
      method: 'POST',
      body: JSON.stringify({ target_soc_pct: targetSoc, requested_kw: requestedKw }),
    }),
  stopEvCharger: (chargerId: number) =>
    request<EVChargerOut>(`/api/ev/chargers/${chargerId}/stop`, { method: 'POST' }),

  // Pricing
  getPricingRules: () => request<PricingRuleOut[]>('/api/pricing/rules'),
  updatePricingRule: (
    category: VehicleCategory,
    payload: Partial<
      Pick<
        PricingRuleOut,
        | 'hourly_rate'
        | 'daily_max'
        | 'grace_minutes'
        | 'peak_multiplier'
        | 'surge_multiplier'
        | 'weekend_multiplier'
        | 'ev_kwh_rate'
        | 'is_active'
      >
    >,
  ) =>
    request<PricingRuleOut>(`/api/pricing/rules/${category}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  estimateFee: (payload: {
    vehicle_category: VehicleCategory;
    duration_minutes: number;
    ev_kwh_consumed: number;
    zone_multiplier: number;
    discount_pct: number;
    simulate_peak: boolean;
    simulate_surge: boolean;
    simulate_weekend: boolean;
  }) =>
    request<FeeBreakdown>('/api/pricing/estimate', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  // Maintenance & Telemetry & Analytics
  getMaintenance: () => request<MaintenanceOut[]>('/api/maintenance'),
  createMaintenance: (payload: {
    target_type: string;
    floor_id: number;
    slot_id?: number | null;
    gate_id?: number | null;
    priority: MaintenancePriority;
    summary: string;
    lock_target: boolean;
  }) =>
    request<MaintenanceOut>('/api/maintenance', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateMaintenance: (
    code: string,
    status: MaintenanceStatus,
    resolutionNotes?: string,
  ) =>
    request<MaintenanceOut>(`/api/maintenance/${encodeURIComponent(code)}`, {
      method: 'PATCH',
      body: JSON.stringify({ status, resolution_notes: resolutionNotes }),
    }),

  getDashboard: () => request<AnalyticsDashboardOut>('/api/analytics/dashboard'),
  getTelemetry: (limit = 60) =>
    request<TelemetryEventOut[]>(`/api/telemetry/events?limit=${limit}`),

  // Simulation
  getSimulationStatus: () => request<SimulationStatusOut>('/api/simulation/status'),
  startSimulation: () =>
    request<SimulationStatusOut>('/api/simulation/start', { method: 'POST' }),
  stopSimulation: () =>
    request<SimulationStatusOut>('/api/simulation/stop', { method: 'POST' }),
  tickSimulation: () =>
    request<{ status: SimulationStatusOut; tick: { ticks: number; actions: string[] } }>(
      '/api/simulation/tick',
      { method: 'POST' },
    ),
  configureSimulation: (tickIntervalSeconds: number) =>
    request<SimulationStatusOut>('/api/simulation/config', {
      method: 'PATCH',
      body: JSON.stringify({ tick_interval_seconds: tickIntervalSeconds }),
    }),
};
