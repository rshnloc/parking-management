"""Pydantic schemas for reservations, EV charging, pricing, maintenance, analytics, and simulation."""

from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.core.enums import (
    AlertSeverity,
    ChargerStatus,
    MaintenancePriority,
    MaintenanceStatus,
    ReservationStatus,
    TelemetryEventType,
    VehicleCategory,
)


class ReservationCreate(BaseModel):
    vehicle_tag: str = Field(min_length=3, max_length=24, pattern="^[A-Za-z0-9-]+$")
    vehicle_category: VehicleCategory
    preferred_floor_id: Optional[int] = None
    slot_id: Optional[int] = None
    requires_ev: bool = False
    requires_accessible: bool = False
    start_time: Optional[datetime] = None
    duration_hours: int = Field(default=3, ge=1, le=72)
    notes: Optional[str] = Field(default=None, max_length=200)


class ReservationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    reservation_code: str
    vehicle_tag: str
    vehicle_category: VehicleCategory
    slot_id: int
    slot_code: Optional[str] = None
    floor_id: int
    floor_code: Optional[str] = None
    status: ReservationStatus
    requires_ev: bool
    requires_accessible: bool
    start_time: datetime
    end_time: datetime
    checked_in_at: Optional[datetime] = None
    created_at: datetime
    notes: Optional[str] = None


class EVChargerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slot_id: int
    slot_code: str
    floor_id: int
    floor_code: str
    charger_code: str
    connector_type: str
    max_power_kw: float
    allocated_power_kw: float
    status: ChargerStatus
    energy_delivered_kwh: float
    session_kwh: float
    current_soc_pct: int
    target_soc_pct: int
    temperature_c: float
    active_ticket_code: Optional[str] = None


class EVFloorLoadOut(BaseModel):
    floor_id: int
    floor_code: str
    floor_name: str
    power_budget_kw: float
    allocated_kw: float
    utilization_pct: float
    active_chargers: int
    total_chargers: int


class EVChargeActionRequest(BaseModel):
    target_soc_pct: Optional[int] = Field(default=90, ge=20, le=100)
    requested_kw: Optional[float] = Field(default=None, ge=3.7, le=150.0)


class PricingRuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    rule_code: str
    name: str
    vehicle_category: VehicleCategory
    hourly_rate: float
    daily_max: float
    grace_minutes: int
    peak_multiplier: float
    surge_multiplier: float
    weekend_multiplier: float
    ev_kwh_rate: float
    is_active: bool
    updated_at: datetime


class PricingRuleUpdate(BaseModel):
    hourly_rate: Optional[float] = Field(default=None, ge=0.5, le=50.0)
    daily_max: Optional[float] = Field(default=None, ge=5.0, le=200.0)
    grace_minutes: Optional[int] = Field(default=None, ge=0, le=60)
    peak_multiplier: Optional[float] = Field(default=None, ge=1.0, le=3.0)
    surge_multiplier: Optional[float] = Field(default=None, ge=1.0, le=3.0)
    weekend_multiplier: Optional[float] = Field(default=None, ge=1.0, le=3.0)
    ev_kwh_rate: Optional[float] = Field(default=None, ge=0.05, le=2.0)
    is_active: Optional[bool] = None


class FeeEstimateRequest(BaseModel):
    vehicle_category: VehicleCategory
    duration_minutes: int = Field(ge=1, le=10080)
    ev_kwh_consumed: float = Field(default=0.0, ge=0.0, le=200.0)
    zone_multiplier: float = Field(default=1.0, ge=0.5, le=3.0)
    discount_pct: float = Field(default=0.0, ge=0.0, le=60.0)
    simulate_peak: bool = False
    simulate_surge: bool = False
    simulate_weekend: bool = False


class MaintenanceCreate(BaseModel):
    target_type: str = Field(pattern="^(SLOT|CHARGER|GATE|SENSOR|VENTILATION)$")
    floor_id: int
    slot_id: Optional[int] = None
    gate_id: Optional[int] = None
    priority: MaintenancePriority = MaintenancePriority.MEDIUM
    summary: str = Field(min_length=5, max_length=200)
    lock_target: bool = True


class MaintenanceResolveRequest(BaseModel):
    status: MaintenanceStatus = MaintenanceStatus.RESOLVED
    resolution_notes: Optional[str] = Field(default=None, max_length=500)


class MaintenanceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    work_order_code: str
    target_type: str
    floor_id: int
    floor_code: Optional[str] = None
    slot_id: Optional[int] = None
    slot_code: Optional[str] = None
    gate_id: Optional[int] = None
    priority: MaintenancePriority
    status: MaintenanceStatus
    summary: str
    resolution_notes: Optional[str] = None
    created_at: datetime
    resolved_at: Optional[datetime] = None


class TelemetryEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_type: TelemetryEventType
    severity: AlertSeverity
    floor_id: Optional[int] = None
    slot_id: Optional[int] = None
    gate_id: Optional[int] = None
    ticket_code: Optional[str] = None
    message: str
    created_at: datetime


class HourlyMetricPoint(BaseModel):
    hour_label: str
    occupied: int
    available: int
    reserved: int
    ev_charging: int
    revenue: float
    entries: int
    exits: int


class ForecastPoint(BaseModel):
    hour_label: str
    predicted_occupancy_pct: float
    confidence_low_pct: float
    confidence_high_pct: float


class AnalyticsDashboardOut(BaseModel):
    facility_code: str
    facility_name: str
    total_slots: int
    occupied_slots: int
    available_slots: int
    reserved_slots: int
    maintenance_slots: int
    fault_slots: int
    occupancy_pct: float
    surge_active: bool
    active_tickets_count: int
    active_reservations_count: int
    open_maintenance_count: int
    ev_chargers_total: int
    ev_chargers_active: int
    ev_total_power_kw: float
    today_revenue: float
    avg_dwell_minutes: float
    revenue_by_category: Dict[str, float]
    occupancy_by_floor: List[Dict[str, object]]
    hourly_trend: List[HourlyMetricPoint]
    occupancy_forecast: List[ForecastPoint]


class SimulationStatusOut(BaseModel):
    running: bool
    tick_interval_seconds: float
    ticks_executed: int
    simulated_entries: int
    simulated_exits: int
    last_tick_at: Optional[datetime] = None


class SimulationConfigRequest(BaseModel):
    tick_interval_seconds: Optional[float] = Field(default=None, ge=1.0, le=30.0)
