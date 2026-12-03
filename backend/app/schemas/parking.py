"""Pydantic schemas for vehicle check-in, slot allocation, checkout, and passes."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.core.enums import PassTier, SlotType, TicketStatus, VehicleCategory


class AllocationCriteria(BaseModel):
    vehicle_category: VehicleCategory
    preferred_floor_id: Optional[int] = None
    prefer_near_elevator: bool = True
    prefer_near_exit: bool = False
    needs_ev_charger: bool = False
    needs_covered: bool = False


class SlotRecommendation(BaseModel):
    slot_id: int
    slot_code: str
    floor_id: int
    floor_code: str
    zone_code: str
    slot_type: SlotType
    has_ev_charger: bool
    is_covered: bool
    distance_to_elevator_m: float
    distance_to_exit_m: float
    score: float
    reasons: List[str]


class VehicleCheckInRequest(BaseModel):
    vehicle_tag: str = Field(min_length=3, max_length=24, pattern="^[A-Za-z0-9-]+$")
    vehicle_category: VehicleCategory
    entry_gate_code: str = "GATE-IN-N"
    preferred_floor_id: Optional[int] = None
    slot_id: Optional[int] = None
    prefer_near_elevator: bool = True
    prefer_near_exit: bool = False
    needs_ev_charger: bool = False
    needs_covered: bool = False
    start_ev_charging: bool = False
    pass_code: Optional[str] = None
    reservation_code: Optional[str] = None


class FeeBreakdown(BaseModel):
    duration_minutes: int
    billable_hours: float
    hourly_rate: float
    grace_applied: bool
    peak_applied: bool
    surge_applied: bool
    weekend_applied: bool
    occupancy_ratio: float
    base_fee: float
    surge_fee: float
    ev_kwh_consumed: float
    ev_energy_fee: float
    discount_amount: float
    daily_cap_applied: bool
    total_fee: float
    currency: str = "USD"


class TicketOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_code: str
    vehicle_tag: str
    vehicle_category: VehicleCategory
    slot_id: int
    slot_code: Optional[str] = None
    floor_code: Optional[str] = None
    zone_code: Optional[str] = None
    entry_gate_id: Optional[int] = None
    exit_gate_id: Optional[int] = None
    pass_id: Optional[int] = None
    reservation_id: Optional[int] = None
    status: TicketStatus
    entry_time: datetime
    exit_time: Optional[datetime] = None
    duration_minutes: int
    base_fee: float
    surge_fee: float
    ev_energy_fee: float
    discount_amount: float
    total_fee: float
    ev_kwh_consumed: float
    payment_method: Optional[str] = None
    is_simulated: bool


class CheckInResponse(BaseModel):
    ticket: TicketOut
    recommendation: SlotRecommendation
    gate_opened: str


class CheckoutQuoteOut(BaseModel):
    ticket: TicketOut
    breakdown: FeeBreakdown


class VehicleCheckoutRequest(BaseModel):
    exit_gate_code: str = "GATE-OUT-E"
    payment_method: str = Field(
        default="CARD_TERMINAL",
        pattern="^(CARD_TERMINAL|KIOSK_TAP|MOBILE_PAY|AUTOMATED_PASS)$",
    )
    lost_ticket: bool = False


class RelocateSlotRequest(BaseModel):
    target_slot_id: int
    reason: Optional[str] = Field(default="Operator relocation", max_length=120)


class ParkingPassCreate(BaseModel):
    tier: PassTier
    vehicle_tag: str = Field(min_length=3, max_length=24, pattern="^[A-Za-z0-9-]+$")
    vehicle_category: VehicleCategory
    discount_pct: Optional[float] = Field(default=None, ge=0.0, le=60.0)
    preferred_floor_id: Optional[int] = None
    valid_days: int = Field(default=30, ge=1, le=365)


class ParkingPassOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    pass_code: str
    tier: PassTier
    vehicle_tag: str
    vehicle_category: VehicleCategory
    discount_pct: float
    preferred_floor_id: Optional[int] = None
    is_active: bool
    valid_from: datetime
    valid_until: datetime
    monthly_entries: int
