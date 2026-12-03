"""Pydantic schemas for floors, zones, parking slots, and facility gates."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.core.enums import (
    ChargerStatus,
    FloorType,
    GateDirection,
    GateStatus,
    SlotStatus,
    SlotType,
    VehicleCategory,
    ZoneCategory,
)


class EVChargerBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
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


class ActiveTicketBrief(BaseModel):
    ticket_code: str
    vehicle_tag: str
    vehicle_category: VehicleCategory
    entry_time: datetime
    ev_kwh_consumed: float


class SlotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    floor_id: int
    zone_id: int
    slot_code: str
    row_idx: int
    col_idx: int
    slot_type: SlotType
    status: SlotStatus
    sensor_health: float
    sensor_online: bool
    has_ev_charger: bool
    is_covered: bool
    distance_to_elevator_m: float
    distance_to_exit_m: float
    last_occupied_at: Optional[datetime] = None
    notes: Optional[str] = None
    charger: Optional[EVChargerBrief] = None
    active_ticket: Optional[ActiveTicketBrief] = None


class SlotStatusUpdate(BaseModel):
    status: SlotStatus
    notes: Optional[str] = Field(default=None, max_length=200)


class ZoneSummaryOut(BaseModel):
    id: int
    floor_id: int
    code: str
    name: str
    category: ZoneCategory
    grid_rows: int
    grid_cols: int
    elevator_proximity_score: int
    exit_proximity_score: int
    base_hourly_multiplier: float
    total_slots: int
    available_slots: int
    occupied_slots: int
    reserved_slots: int
    maintenance_slots: int
    slots: List[SlotOut] = []


class FloorSummaryOut(BaseModel):
    id: int
    code: str
    name: str
    level_order: int
    floor_type: FloorType
    height_clearance_cm: int
    ev_power_budget_kw: float
    ev_power_used_kw: float
    lighting_mode: str
    ventilation_level: str
    elevator_count: int
    ramp_access: str
    is_active: bool
    total_slots: int
    available_slots: int
    occupied_slots: int
    reserved_slots: int
    maintenance_slots: int
    fault_slots: int
    ev_total_bays: int
    ev_charging_bays: int
    occupancy_pct: float


class FloorDetailOut(FloorSummaryOut):
    zones: List[ZoneSummaryOut] = []


class FloorEnvironmentUpdate(BaseModel):
    lighting_mode: Optional[str] = Field(default=None, pattern="^(AUTO_ECO|FULL|DIM)$")
    ventilation_level: Optional[str] = Field(default=None, pattern="^(NORMAL|BOOST|ECO)$")
    ev_power_budget_kw: Optional[float] = Field(default=None, ge=20.0, le=500.0)
    is_active: Optional[bool] = None


class GateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    gate_code: str
    name: str
    direction: GateDirection
    floor_id: int
    status: GateStatus
    lpr_camera_online: bool
    barrier_cycles: int
    last_triggered_at: Optional[datetime] = None


class GateActionRequest(BaseModel):
    action: str = Field(pattern="^(PULSE_OPEN|LOCK|UNLOCK|RESET_FAULT)$")
    reason: Optional[str] = Field(default=None, max_length=120)
