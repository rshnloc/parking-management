"""Maintenance work order lifecycle and hardware lock management."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.enums import (
    AlertSeverity,
    ChargerStatus,
    GateStatus,
    MaintenanceStatus,
    SlotStatus,
    TelemetryEventType,
    TicketStatus,
)
from app.core.exceptions import EntityNotFoundError, InvalidStateTransitionError
from app.db.models import Floor, Gate, MaintenanceTicket, ParkingSlot, ParkingTicket
from app.schemas.operations import MaintenanceCreate, MaintenanceOut, MaintenanceResolveRequest
from app.services.telemetry_service import record_telemetry


def _maint_to_out(
    wo: MaintenanceTicket,
    floor_code: Optional[str],
    slot_code: Optional[str],
) -> MaintenanceOut:
    return MaintenanceOut(
        id=wo.id,
        work_order_code=wo.work_order_code,
        target_type=wo.target_type,
        floor_id=wo.floor_id,
        floor_code=floor_code,
        slot_id=wo.slot_id,
        slot_code=slot_code,
        gate_id=wo.gate_id,
        priority=wo.priority,
        status=wo.status,
        summary=wo.summary,
        resolution_notes=wo.resolution_notes,
        created_at=wo.created_at,
        resolved_at=wo.resolved_at,
    )


def list_maintenance_tickets(
    db: Session, status: Optional[MaintenanceStatus] = None
) -> List[MaintenanceOut]:
    """List maintenance work orders ordered newest first."""
    stmt = select(MaintenanceTicket)
    if status is not None:
        stmt = stmt.where(MaintenanceTicket.status == status)
    stmt = stmt.order_by(desc(MaintenanceTicket.created_at), desc(MaintenanceTicket.id))
    rows = list(db.scalars(stmt).all())
    if not rows:
        return []

    floors = {f.id: f.code for f in db.scalars(select(Floor)).all()}
    slot_ids = {r.slot_id for r in rows if r.slot_id is not None}
    slots = (
        {s.id: s.slot_code for s in db.scalars(select(ParkingSlot).where(ParkingSlot.id.in_(slot_ids))).all()}
        if slot_ids
        else {}
    )
    return [_maint_to_out(r, floors.get(r.floor_id), slots.get(r.slot_id) if r.slot_id else None) for r in rows]


def create_maintenance_ticket(db: Session, req: MaintenanceCreate) -> MaintenanceOut:
    """Create a maintenance work order and optionally lock the affected slot/charger/gate."""
    floor = db.get(Floor, req.floor_id)
    if floor is None:
        raise EntityNotFoundError(f"Floor {req.floor_id} not found")

    slot: Optional[ParkingSlot] = None
    if req.slot_id is not None:
        slot = db.get(ParkingSlot, req.slot_id)
        if slot is None:
            raise EntityNotFoundError(f"Slot {req.slot_id} not found")
        if req.lock_target:
            active_ticket = db.scalar(
                select(ParkingTicket).where(
                    ParkingTicket.slot_id == slot.id,
                    ParkingTicket.status == TicketStatus.ACTIVE,
                )
            )
            if active_ticket is not None:
                raise InvalidStateTransitionError(
                    f"Slot {slot.slot_code} is occupied by {active_ticket.ticket_code}; relocate before locking"
                )
            slot.status = SlotStatus.FAULT if req.target_type == "SENSOR" else SlotStatus.MAINTENANCE
            if req.target_type == "SENSOR":
                slot.sensor_online = False
                slot.sensor_health = 42.0
            if slot.charger:
                slot.charger.status = ChargerStatus.OFFLINE
                slot.charger.allocated_power_kw = 0.0

    gate: Optional[Gate] = None
    if req.gate_id is not None:
        gate = db.get(Gate, req.gate_id)
        if gate is None:
            raise EntityNotFoundError(f"Gate {req.gate_id} not found")
        if req.lock_target:
            gate.status = GateStatus.LOCKED

    wocode = f"WO-{uuid.uuid4().hex[:5].upper()}"
    wo = MaintenanceTicket(
        work_order_code=wocode,
        target_type=req.target_type,
        floor_id=req.floor_id,
        slot_id=req.slot_id,
        gate_id=req.gate_id,
        priority=req.priority,
        status=MaintenanceStatus.OPEN,
        summary=req.summary,
    )
    db.add(wo)
    record_telemetry(
        db,
        TelemetryEventType.MAINTENANCE_OPENED,
        f"Work order {wocode} opened ({req.target_type}): {req.summary}",
        severity=AlertSeverity.WARNING,
        floor_id=req.floor_id,
        slot_id=req.slot_id,
        gate_id=req.gate_id,
    )
    db.commit()
    db.refresh(wo)
    return _maint_to_out(wo, floor.code, slot.slot_code if slot else None)


def update_maintenance_ticket(
    db: Session, work_order_code: str, req: MaintenanceResolveRequest
) -> MaintenanceOut:
    """Update or resolve a work order, restoring locked infrastructure to service."""
    wo = db.scalar(
        select(MaintenanceTicket).where(
            MaintenanceTicket.work_order_code == work_order_code.strip().upper()
        )
    )
    if wo is None:
        raise EntityNotFoundError(f"Work order {work_order_code} not found")

    wo.status = req.status
    if req.resolution_notes is not None:
        wo.resolution_notes = req.resolution_notes

    slot_code: Optional[str] = None
    if wo.slot_id is not None:
        slot = db.get(ParkingSlot, wo.slot_id)
        if slot:
            slot_code = slot.slot_code
            if req.status == MaintenanceStatus.RESOLVED:
                if slot.status in (SlotStatus.MAINTENANCE, SlotStatus.FAULT):
                    slot.status = SlotStatus.AVAILABLE
                slot.sensor_online = True
                slot.sensor_health = 99.5
                if slot.charger and slot.charger.status == ChargerStatus.OFFLINE:
                    slot.charger.status = ChargerStatus.IDLE

    if wo.gate_id is not None and req.status == MaintenanceStatus.RESOLVED:
        gate = db.get(Gate, wo.gate_id)
        if gate and gate.status in (GateStatus.LOCKED, GateStatus.FAULT):
            gate.status = GateStatus.OPERATIONAL
            gate.lpr_camera_online = True

    if req.status == MaintenanceStatus.RESOLVED:
        wo.resolved_at = datetime.now(timezone.utc)
        record_telemetry(
            db,
            TelemetryEventType.MAINTENANCE_RESOLVED,
            f"Work order {wo.work_order_code} resolved; hardware restored",
            severity=AlertSeverity.INFO,
            floor_id=wo.floor_id,
            slot_id=wo.slot_id,
            gate_id=wo.gate_id,
        )

    db.commit()
    db.refresh(wo)
    floor = db.get(Floor, wo.floor_id)
    return _maint_to_out(wo, floor.code if floor else None, slot_code)
