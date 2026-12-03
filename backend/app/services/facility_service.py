"""Facility infrastructure queries and updates for floors, zones, slots, and gates."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.enums import (
    AlertSeverity,
    ChargerStatus,
    GateStatus,
    SlotStatus,
    TelemetryEventType,
    TicketStatus,
)
from app.core.events import event_hub
from app.core.exceptions import EntityNotFoundError, InvalidStateTransitionError
from app.db.models import Floor, Gate, ParkingSlot, ParkingTicket, Zone
from app.schemas.facility import (
    ActiveTicketBrief,
    EVChargerBrief,
    FloorDetailOut,
    FloorEnvironmentUpdate,
    FloorSummaryOut,
    GateActionRequest,
    SlotOut,
    SlotStatusUpdate,
    ZoneSummaryOut,
)
from app.services.telemetry_service import record_telemetry


def _active_tickets_by_slot(db: Session) -> Dict[int, ParkingTicket]:
    tickets = db.scalars(
        select(ParkingTicket).where(ParkingTicket.status == TicketStatus.ACTIVE)
    ).all()
    return {t.slot_id: t for t in tickets}


def _build_slot_out(slot: ParkingSlot, active_ticket: Optional[ParkingTicket]) -> SlotOut:
    charger_brief = EVChargerBrief.model_validate(slot.charger) if slot.charger else None
    ticket_brief = (
        ActiveTicketBrief(
            ticket_code=active_ticket.ticket_code,
            vehicle_tag=active_ticket.vehicle_tag,
            vehicle_category=active_ticket.vehicle_category,
            entry_time=active_ticket.entry_time,
            ev_kwh_consumed=active_ticket.ev_kwh_consumed,
        )
        if active_ticket
        else None
    )
    return SlotOut(
        id=slot.id,
        floor_id=slot.floor_id,
        zone_id=slot.zone_id,
        slot_code=slot.slot_code,
        row_idx=slot.row_idx,
        col_idx=slot.col_idx,
        slot_type=slot.slot_type,
        status=slot.status,
        sensor_health=slot.sensor_health,
        sensor_online=slot.sensor_online,
        has_ev_charger=slot.has_ev_charger,
        is_covered=slot.is_covered,
        distance_to_elevator_m=slot.distance_to_elevator_m,
        distance_to_exit_m=slot.distance_to_exit_m,
        last_occupied_at=slot.last_occupied_at,
        notes=slot.notes,
        charger=charger_brief,
        active_ticket=ticket_brief,
    )


def _summarize_floor(floor: Floor, slots: List[ParkingSlot]) -> FloorSummaryOut:
    total = len(slots)
    avail = sum(1 for s in slots if s.status == SlotStatus.AVAILABLE)
    occ = sum(1 for s in slots if s.status == SlotStatus.OCCUPIED)
    res = sum(1 for s in slots if s.status == SlotStatus.RESERVED)
    maint = sum(1 for s in slots if s.status == SlotStatus.MAINTENANCE)
    fault = sum(1 for s in slots if s.status == SlotStatus.FAULT)
    ev_bays = [s for s in slots if s.has_ev_charger]
    ev_charging = sum(
        1
        for s in ev_bays
        if s.charger and s.charger.status in (ChargerStatus.CHARGING, ChargerStatus.THROTTLED)
    )
    ev_used_kw = round(
        sum(s.charger.allocated_power_kw for s in ev_bays if s.charger),
        1,
    )
    occ_pct = round(((occ + res) / total) * 100.0, 1) if total > 0 else 0.0

    return FloorSummaryOut(
        id=floor.id,
        code=floor.code,
        name=floor.name,
        level_order=floor.level_order,
        floor_type=floor.floor_type,
        height_clearance_cm=floor.height_clearance_cm,
        ev_power_budget_kw=floor.ev_power_budget_kw,
        ev_power_used_kw=ev_used_kw,
        lighting_mode=floor.lighting_mode,
        ventilation_level=floor.ventilation_level,
        elevator_count=floor.elevator_count,
        ramp_access=floor.ramp_access,
        is_active=floor.is_active,
        total_slots=total,
        available_slots=avail,
        occupied_slots=occ,
        reserved_slots=res,
        maintenance_slots=maint,
        fault_slots=fault,
        ev_total_bays=len(ev_bays),
        ev_charging_bays=ev_charging,
        occupancy_pct=occ_pct,
    )


def list_floors_summary(db: Session) -> List[FloorSummaryOut]:
    """Return ordered summary metrics for all parking floors."""
    floors = db.scalars(
        select(Floor)
        .options(joinedload(Floor.slots).joinedload(ParkingSlot.charger))
        .order_by(Floor.level_order.asc())
    ).unique().all()
    return [_summarize_floor(f, f.slots) for f in floors]


def get_floor_detail(db: Session, floor_id: int) -> FloorDetailOut:
    """Return complete zone and slot layout for a specific floor."""
    floor = db.scalar(
        select(Floor)
        .options(
            joinedload(Floor.zones).joinedload(Zone.slots).joinedload(ParkingSlot.charger),
            joinedload(Floor.slots).joinedload(ParkingSlot.charger),
        )
        .where(Floor.id == floor_id)
    )
    if floor is None:
        raise EntityNotFoundError(f"Floor {floor_id} not found")

    active_map = _active_tickets_by_slot(db)
    summary = _summarize_floor(floor, floor.slots)

    zone_outs: List[ZoneSummaryOut] = []
    for zone in sorted(floor.zones, key=lambda z: z.code):
        zslots = sorted(zone.slots, key=lambda s: (s.row_idx, s.col_idx))
        slot_outs = [_build_slot_out(s, active_map.get(s.id)) for s in zslots]
        zone_outs.append(
            ZoneSummaryOut(
                id=zone.id,
                floor_id=zone.floor_id,
                code=zone.code,
                name=zone.name,
                category=zone.category,
                grid_rows=zone.grid_rows,
                grid_cols=zone.grid_cols,
                elevator_proximity_score=zone.elevator_proximity_score,
                exit_proximity_score=zone.exit_proximity_score,
                base_hourly_multiplier=zone.base_hourly_multiplier,
                total_slots=len(zslots),
                available_slots=sum(1 for s in zslots if s.status == SlotStatus.AVAILABLE),
                occupied_slots=sum(1 for s in zslots if s.status == SlotStatus.OCCUPIED),
                reserved_slots=sum(1 for s in zslots if s.status == SlotStatus.RESERVED),
                maintenance_slots=sum(
                    1 for s in zslots if s.status in (SlotStatus.MAINTENANCE, SlotStatus.FAULT)
                ),
                slots=slot_outs,
            )
        )

    return FloorDetailOut(**summary.model_dump(), zones=zone_outs)


def update_floor_environment(
    db: Session, floor_id: int, req: FloorEnvironmentUpdate
) -> FloorSummaryOut:
    """Update lighting, ventilation, EV power budget, or floor active state."""
    floor = db.scalar(
        select(Floor)
        .options(joinedload(Floor.slots).joinedload(ParkingSlot.charger))
        .where(Floor.id == floor_id)
    )
    if floor is None:
        raise EntityNotFoundError(f"Floor {floor_id} not found")

    if req.lighting_mode is not None:
        floor.lighting_mode = req.lighting_mode
    if req.ventilation_level is not None:
        floor.ventilation_level = req.ventilation_level
    if req.ev_power_budget_kw is not None:
        floor.ev_power_budget_kw = req.ev_power_budget_kw
    if req.is_active is not None:
        floor.is_active = req.is_active

    db.commit()
    db.refresh(floor)
    event_hub.broadcast_sync(
        "FLOOR_UPDATED",
        {
            "floor_id": floor.id,
            "floor_code": floor.code,
            "lighting_mode": floor.lighting_mode,
            "ventilation_level": floor.ventilation_level,
            "is_active": floor.is_active,
        },
    )
    return _summarize_floor(floor, floor.slots)


def list_slots(
    db: Session,
    *,
    floor_id: Optional[int] = None,
    status: Optional[SlotStatus] = None,
    ev_only: bool = False,
) -> List[SlotOut]:
    """Filterable list of parking slots."""
    stmt = select(ParkingSlot).options(joinedload(ParkingSlot.charger))
    if floor_id is not None:
        stmt = stmt.where(ParkingSlot.floor_id == floor_id)
    if status is not None:
        stmt = stmt.where(ParkingSlot.status == status)
    if ev_only:
        stmt = stmt.where(ParkingSlot.has_ev_charger.is_(True))
    stmt = stmt.order_by(ParkingSlot.floor_id, ParkingSlot.slot_code)
    slots = db.scalars(stmt).all()
    active_map = _active_tickets_by_slot(db)
    return [_build_slot_out(s, active_map.get(s.id)) for s in slots]


def update_slot_status(db: Session, slot_id: int, req: SlotStatusUpdate) -> SlotOut:
    """Manually change a slot's operational status (guarded against active sessions)."""
    slot = db.scalar(
        select(ParkingSlot)
        .options(joinedload(ParkingSlot.charger))
        .where(ParkingSlot.id == slot_id)
    )
    if slot is None:
        raise EntityNotFoundError(f"Slot {slot_id} not found")

    active_ticket = db.scalar(
        select(ParkingTicket).where(
            ParkingTicket.slot_id == slot.id,
            ParkingTicket.status == TicketStatus.ACTIVE,
        )
    )
    if active_ticket is not None and req.status != SlotStatus.OCCUPIED:
        raise InvalidStateTransitionError(
            f"Slot {slot.slot_code} has active ticket {active_ticket.ticket_code}; checkout or relocate first"
        )

    slot.status = req.status
    if req.notes is not None:
        slot.notes = req.notes

    if req.status in (SlotStatus.MAINTENANCE, SlotStatus.FAULT) and slot.charger:
        slot.charger.status = ChargerStatus.OFFLINE
        slot.charger.allocated_power_kw = 0.0
    elif req.status == SlotStatus.AVAILABLE:
        slot.sensor_online = True
        slot.sensor_health = max(slot.sensor_health, 98.0)
        if slot.charger and slot.charger.status == ChargerStatus.OFFLINE:
            slot.charger.status = ChargerStatus.IDLE

    record_telemetry(
        db,
        TelemetryEventType.SENSOR_FAULT if req.status == SlotStatus.FAULT else TelemetryEventType.SENSOR_RECOVERED,
        f"Slot {slot.slot_code} status changed to {req.status.value}",
        severity=AlertSeverity.WARNING if req.status in (SlotStatus.FAULT, SlotStatus.MAINTENANCE) else AlertSeverity.INFO,
        floor_id=slot.floor_id,
        slot_id=slot.id,
    )
    db.commit()
    db.refresh(slot)
    return _build_slot_out(slot, active_ticket)


def list_gates(db: Session) -> List[Gate]:
    """List all facility entry and exit gates."""
    return list(db.scalars(select(Gate).order_by(Gate.id)).all())


def execute_gate_action(db: Session, gate_id: int, req: GateActionRequest) -> Gate:
    """Trigger an operational barrier command on an entry or exit gate."""
    gate = db.get(Gate, gate_id)
    if gate is None:
        raise EntityNotFoundError(f"Gate {gate_id} not found")

    now = datetime.now(timezone.utc)
    if req.action == "PULSE_OPEN":
        if gate.status == GateStatus.LOCKED:
            raise InvalidStateTransitionError(f"Gate {gate.gate_code} is locked; unlock before pulsing")
        gate.barrier_cycles += 1
        gate.last_triggered_at = now
        msg = f"Barrier pulsed open at {gate.gate_code}"
    elif req.action == "LOCK":
        gate.status = GateStatus.LOCKED
        msg = f"Gate {gate.gate_code} locked by operator"
    elif req.action == "UNLOCK":
        gate.status = GateStatus.OPERATIONAL
        msg = f"Gate {gate.gate_code} unlocked and restored to operational"
    else:  # RESET_FAULT
        gate.status = GateStatus.OPERATIONAL
        gate.lpr_camera_online = True
        msg = f"Gate {gate.gate_code} fault cleared"

    if req.reason:
        msg = f"{msg} ({req.reason})"

    record_telemetry(
        db,
        TelemetryEventType.GATE_ACTION,
        msg,
        severity=AlertSeverity.WARNING if req.action == "LOCK" else AlertSeverity.INFO,
        floor_id=gate.floor_id,
        gate_id=gate.id,
    )
    db.commit()
    db.refresh(gate)
    return gate
