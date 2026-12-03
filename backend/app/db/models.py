"""SQLAlchemy ORM models for the Multi-Floor Parking Management System."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum as SAEnum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import (
    AlertSeverity,
    ChargerStatus,
    FloorType,
    GateDirection,
    GateStatus,
    MaintenancePriority,
    MaintenanceStatus,
    PassTier,
    ReservationStatus,
    SlotStatus,
    SlotType,
    TelemetryEventType,
    TicketStatus,
    VehicleCategory,
    ZoneCategory,
)
from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Floor(Base):
    __tablename__ = "floors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    level_order: Mapped[int] = mapped_column(Integer, unique=True, nullable=False)
    floor_type: Mapped[FloorType] = mapped_column(SAEnum(FloorType), nullable=False)
    height_clearance_cm: Mapped[int] = mapped_column(Integer, default=240, nullable=False)
    ev_power_budget_kw: Mapped[float] = mapped_column(Float, default=120.0, nullable=False)
    lighting_mode: Mapped[str] = mapped_column(String(24), default="AUTO_ECO", nullable=False)
    ventilation_level: Mapped[str] = mapped_column(String(24), default="NORMAL", nullable=False)
    elevator_count: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    ramp_access: Mapped[str] = mapped_column(String(40), default="DUAL_SPIRAL", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    zones: Mapped[List["Zone"]] = relationship(
        back_populates="floor", cascade="all, delete-orphan", order_by="Zone.code"
    )
    slots: Mapped[List["ParkingSlot"]] = relationship(
        back_populates="floor", cascade="all, delete-orphan"
    )


class Zone(Base):
    __tablename__ = "zones"
    __table_args__ = (UniqueConstraint("floor_id", "code", name="uq_zone_floor_code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    floor_id: Mapped[int] = mapped_column(ForeignKey("floors.id", ondelete="CASCADE"), nullable=False)
    code: Mapped[str] = mapped_column(String(16), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    category: Mapped[ZoneCategory] = mapped_column(SAEnum(ZoneCategory), nullable=False)
    grid_rows: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    grid_cols: Mapped[int] = mapped_column(Integer, default=6, nullable=False)
    elevator_proximity_score: Mapped[int] = mapped_column(Integer, default=75, nullable=False)
    exit_proximity_score: Mapped[int] = mapped_column(Integer, default=75, nullable=False)
    base_hourly_multiplier: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)

    floor: Mapped["Floor"] = relationship(back_populates="zones")
    slots: Mapped[List["ParkingSlot"]] = relationship(
        back_populates="zone", cascade="all, delete-orphan", order_by="ParkingSlot.slot_code"
    )


class ParkingSlot(Base):
    __tablename__ = "parking_slots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    floor_id: Mapped[int] = mapped_column(ForeignKey("floors.id", ondelete="CASCADE"), nullable=False, index=True)
    zone_id: Mapped[int] = mapped_column(ForeignKey("zones.id", ondelete="CASCADE"), nullable=False, index=True)
    slot_code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False, index=True)
    row_idx: Mapped[int] = mapped_column(Integer, nullable=False)
    col_idx: Mapped[int] = mapped_column(Integer, nullable=False)
    slot_type: Mapped[SlotType] = mapped_column(SAEnum(SlotType), nullable=False, index=True)
    status: Mapped[SlotStatus] = mapped_column(
        SAEnum(SlotStatus), default=SlotStatus.AVAILABLE, nullable=False, index=True
    )
    sensor_health: Mapped[float] = mapped_column(Float, default=99.5, nullable=False)
    sensor_online: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    has_ev_charger: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_covered: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    distance_to_elevator_m: Mapped[float] = mapped_column(Float, default=20.0, nullable=False)
    distance_to_exit_m: Mapped[float] = mapped_column(Float, default=35.0, nullable=False)
    last_occupied_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)

    floor: Mapped["Floor"] = relationship(back_populates="slots")
    zone: Mapped["Zone"] = relationship(back_populates="slots")
    charger: Mapped[Optional["EVCharger"]] = relationship(
        back_populates="slot", uselist=False, cascade="all, delete-orphan"
    )


class EVCharger(Base):
    __tablename__ = "ev_chargers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    slot_id: Mapped[int] = mapped_column(
        ForeignKey("parking_slots.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    charger_code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False, index=True)
    connector_type: Mapped[str] = mapped_column(String(20), default="CCS2", nullable=False)
    max_power_kw: Mapped[float] = mapped_column(Float, default=22.0, nullable=False)
    allocated_power_kw: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    status: Mapped[ChargerStatus] = mapped_column(
        SAEnum(ChargerStatus), default=ChargerStatus.IDLE, nullable=False
    )
    energy_delivered_kwh: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    session_kwh: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    current_soc_pct: Mapped[int] = mapped_column(Integer, default=45, nullable=False)
    target_soc_pct: Mapped[int] = mapped_column(Integer, default=90, nullable=False)
    temperature_c: Mapped[float] = mapped_column(Float, default=31.0, nullable=False)
    active_ticket_code: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)

    slot: Mapped["ParkingSlot"] = relationship(back_populates="charger")


class Gate(Base):
    __tablename__ = "gates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    gate_code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    direction: Mapped[GateDirection] = mapped_column(SAEnum(GateDirection), nullable=False)
    floor_id: Mapped[int] = mapped_column(ForeignKey("floors.id", ondelete="CASCADE"), nullable=False)
    status: Mapped[GateStatus] = mapped_column(
        SAEnum(GateStatus), default=GateStatus.OPERATIONAL, nullable=False
    )
    lpr_camera_online: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    barrier_cycles: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_triggered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class ParkingPass(Base):
    """Anonymous facility pass tiers without storing personal or contact details."""

    __tablename__ = "parking_passes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    pass_code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False, index=True)
    tier: Mapped[PassTier] = mapped_column(SAEnum(PassTier), nullable=False)
    vehicle_tag: Mapped[str] = mapped_column(String(24), unique=True, nullable=False, index=True)
    vehicle_category: Mapped[VehicleCategory] = mapped_column(SAEnum(VehicleCategory), nullable=False)
    discount_pct: Mapped[float] = mapped_column(Float, default=20.0, nullable=False)
    preferred_floor_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("floors.id", ondelete="SET NULL"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    valid_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    valid_until: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    monthly_entries: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class Reservation(Base):
    """Advance slot booking tied only to synthetic vehicle tags and slot assignments."""

    __tablename__ = "reservations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    reservation_code: Mapped[str] = mapped_column(String(28), unique=True, nullable=False, index=True)
    vehicle_tag: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    vehicle_category: Mapped[VehicleCategory] = mapped_column(SAEnum(VehicleCategory), nullable=False)
    slot_id: Mapped[int] = mapped_column(ForeignKey("parking_slots.id", ondelete="CASCADE"), nullable=False)
    floor_id: Mapped[int] = mapped_column(ForeignKey("floors.id", ondelete="CASCADE"), nullable=False)
    status: Mapped[ReservationStatus] = mapped_column(
        SAEnum(ReservationStatus), default=ReservationStatus.CONFIRMED, nullable=False, index=True
    )
    requires_ev: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    requires_accessible: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    checked_in_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)


class ParkingTicket(Base):
    """Active and historical parking session tickets."""

    __tablename__ = "parking_tickets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticket_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    vehicle_tag: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    vehicle_category: Mapped[VehicleCategory] = mapped_column(SAEnum(VehicleCategory), nullable=False)
    slot_id: Mapped[int] = mapped_column(ForeignKey("parking_slots.id", ondelete="CASCADE"), nullable=False, index=True)
    entry_gate_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("gates.id", ondelete="SET NULL"), nullable=True
    )
    exit_gate_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("gates.id", ondelete="SET NULL"), nullable=True
    )
    pass_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("parking_passes.id", ondelete="SET NULL"), nullable=True
    )
    reservation_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("reservations.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[TicketStatus] = mapped_column(
        SAEnum(TicketStatus), default=TicketStatus.ACTIVE, nullable=False, index=True
    )
    entry_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    exit_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    base_fee: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    surge_fee: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    ev_energy_fee: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    discount_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    total_fee: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    ev_kwh_consumed: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    payment_method: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class PricingRule(Base):
    """Configurable rate table per vehicle category."""

    __tablename__ = "pricing_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rule_code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    vehicle_category: Mapped[VehicleCategory] = mapped_column(
        SAEnum(VehicleCategory), unique=True, nullable=False
    )
    hourly_rate: Mapped[float] = mapped_column(Float, nullable=False)
    daily_max: Mapped[float] = mapped_column(Float, nullable=False)
    grace_minutes: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    peak_multiplier: Mapped[float] = mapped_column(Float, default=1.25, nullable=False)
    surge_multiplier: Mapped[float] = mapped_column(Float, default=1.35, nullable=False)
    weekend_multiplier: Mapped[float] = mapped_column(Float, default=1.10, nullable=False)
    ev_kwh_rate: Mapped[float] = mapped_column(Float, default=0.34, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class MaintenanceTicket(Base):
    """Facility work orders for slots, EV chargers, gates, and sensors."""

    __tablename__ = "maintenance_tickets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    work_order_code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False, index=True)
    target_type: Mapped[str] = mapped_column(String(24), nullable=False)
    floor_id: Mapped[int] = mapped_column(ForeignKey("floors.id", ondelete="CASCADE"), nullable=False)
    slot_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("parking_slots.id", ondelete="SET NULL"), nullable=True
    )
    gate_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("gates.id", ondelete="SET NULL"), nullable=True
    )
    priority: Mapped[MaintenancePriority] = mapped_column(
        SAEnum(MaintenancePriority), default=MaintenancePriority.MEDIUM, nullable=False
    )
    status: Mapped[MaintenanceStatus] = mapped_column(
        SAEnum(MaintenanceStatus), default=MaintenanceStatus.OPEN, nullable=False, index=True
    )
    summary: Mapped[str] = mapped_column(String(200), nullable=False)
    resolution_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class TelemetryEvent(Base):
    """Audit and telemetry log for gates, sensors, slots, and charging stations."""

    __tablename__ = "telemetry_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_type: Mapped[TelemetryEventType] = mapped_column(SAEnum(TelemetryEventType), nullable=False, index=True)
    severity: Mapped[AlertSeverity] = mapped_column(
        SAEnum(AlertSeverity), default=AlertSeverity.INFO, nullable=False
    )
    floor_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("floors.id", ondelete="SET NULL"), nullable=True
    )
    slot_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("parking_slots.id", ondelete="SET NULL"), nullable=True
    )
    gate_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("gates.id", ondelete="SET NULL"), nullable=True
    )
    ticket_code: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    message: Mapped[str] = mapped_column(String(255), nullable=False)
    metadata_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


class HourlySnapshot(Base):
    """Time-series hourly snapshots for analytics and occupancy forecasting."""

    __tablename__ = "hourly_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    snapshot_hour: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    floor_id: Mapped[int] = mapped_column(ForeignKey("floors.id", ondelete="CASCADE"), nullable=False, index=True)
    occupied_count: Mapped[int] = mapped_column(Integer, nullable=False)
    available_count: Mapped[int] = mapped_column(Integer, nullable=False)
    reserved_count: Mapped[int] = mapped_column(Integer, nullable=False)
    ev_charging_count: Mapped[int] = mapped_column(Integer, nullable=False)
    revenue_amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    entries_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    exits_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
