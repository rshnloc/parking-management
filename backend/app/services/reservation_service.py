"""Advance slot reservation management, conflict checking, check-in conversion, and no-show sweeps."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from sqlalchemy import desc, select
from sqlalchemy.orm import Session, joinedload

from app.core.enums import (
    AlertSeverity,
    ReservationStatus,
    SlotStatus,
    TelemetryEventType,
    VehicleCategory,
)
from app.core.exceptions import (
    EntityNotFoundError,
    InvalidStateTransitionError,
    ReservationConflictError,
    SlotUnavailableError,
)
from app.db.models import ParkingSlot, Reservation
from app.schemas.operations import ReservationCreate, ReservationOut
from app.schemas.parking import AllocationCriteria, CheckInResponse, VehicleCheckInRequest
from app.services.allocation_engine import is_slot_compatible, select_best_slot
from app.services.parking_service import check_in_vehicle
from app.services.telemetry_service import record_telemetry


def _res_to_out(res: Reservation, slot: Optional[ParkingSlot] = None) -> ReservationOut:
    return ReservationOut(
        id=res.id,
        reservation_code=res.reservation_code,
        vehicle_tag=res.vehicle_tag,
        vehicle_category=res.vehicle_category,
        slot_id=res.slot_id,
        slot_code=slot.slot_code if slot else None,
        floor_id=res.floor_id,
        floor_code=slot.floor.code if slot and slot.floor else None,
        status=res.status,
        requires_ev=res.requires_ev,
        requires_accessible=res.requires_accessible,
        start_time=res.start_time,
        end_time=res.end_time,
        checked_in_at=res.checked_in_at,
        created_at=res.created_at,
        notes=res.notes,
    )


def list_reservations(
    db: Session, status: Optional[ReservationStatus] = None
) -> List[ReservationOut]:
    """List reservations ordered newest first."""
    stmt = select(Reservation)
    if status is not None:
        stmt = stmt.where(Reservation.status == status)
    stmt = stmt.order_by(desc(Reservation.created_at), desc(Reservation.id))
    rows = list(db.scalars(stmt).all())
    if not rows:
        return []
    slot_ids = {r.slot_id for r in rows}
    slots = db.scalars(
        select(ParkingSlot).options(joinedload(ParkingSlot.floor)).where(ParkingSlot.id.in_(slot_ids))
    ).all()
    slot_map = {s.id: s for s in slots}
    return [_res_to_out(r, slot_map.get(r.slot_id)) for r in rows]


def create_reservation(db: Session, req: ReservationCreate) -> ReservationOut:
    """Create a confirmed advance reservation and place a hold on the assigned slot."""
    normalized_tag = req.vehicle_tag.strip().upper()
    start_dt = req.start_time or datetime.now(timezone.utc)
    if start_dt.tzinfo is None:
        start_dt = start_dt.replace(tzinfo=timezone.utc)
    end_dt = start_dt + timedelta(hours=req.duration_hours)

    # Check overlapping confirmed reservation for the same vehicle tag
    overlap_tag = db.scalar(
        select(Reservation).where(
            Reservation.vehicle_tag == normalized_tag,
            Reservation.status == ReservationStatus.CONFIRMED,
            Reservation.end_time > start_dt,
            Reservation.start_time < end_dt,
        )
    )
    if overlap_tag is not None:
        raise ReservationConflictError(
            f"Vehicle tag {normalized_tag} already holds reservation {overlap_tag.reservation_code}"
        )

    if req.slot_id is not None:
        slot = db.scalar(
            select(ParkingSlot)
            .options(joinedload(ParkingSlot.floor))
            .where(ParkingSlot.id == req.slot_id)
        )
        if slot is None:
            raise EntityNotFoundError(f"Slot {req.slot_id} not found")
        if slot.status != SlotStatus.AVAILABLE:
            raise SlotUnavailableError(f"Slot {slot.slot_code} is {slot.status.value}")
        if not is_slot_compatible(req.vehicle_category, slot, slot.floor):
            raise InvalidStateTransitionError(f"Slot {slot.slot_code} is incompatible with {req.vehicle_category.value}")
    else:
        vcat = req.vehicle_category
        if req.requires_accessible and vcat != VehicleCategory.ACCESSIBLE:
            vcat = VehicleCategory.ACCESSIBLE
        criteria = AllocationCriteria(
            vehicle_category=vcat,
            preferred_floor_id=req.preferred_floor_id,
            prefer_near_elevator=True,
            needs_ev_charger=req.requires_ev,
        )
        rec = select_best_slot(db, criteria)
        slot = db.scalar(
            select(ParkingSlot)
            .options(joinedload(ParkingSlot.floor))
            .where(ParkingSlot.id == rec.slot_id)
        )
        assert slot is not None

    slot.status = SlotStatus.RESERVED
    rcode = f"RES-{uuid.uuid4().hex[:6].upper()}"
    res = Reservation(
        reservation_code=rcode,
        vehicle_tag=normalized_tag,
        vehicle_category=req.vehicle_category,
        slot_id=slot.id,
        floor_id=slot.floor_id,
        status=ReservationStatus.CONFIRMED,
        requires_ev=req.requires_ev,
        requires_accessible=req.requires_accessible,
        start_time=start_dt,
        end_time=end_dt,
        notes=req.notes,
    )
    db.add(res)
    record_telemetry(
        db,
        TelemetryEventType.RESERVATION_CREATED,
        f"Reservation {rcode} confirmed on {slot.slot_code} for {normalized_tag}",
        severity=AlertSeverity.INFO,
        floor_id=slot.floor_id,
        slot_id=slot.id,
    )
    db.commit()
    db.refresh(res)
    return _res_to_out(res, slot)


def cancel_reservation(db: Session, reservation_code: str) -> ReservationOut:
    """Cancel a confirmed reservation and release the held slot."""
    res = db.scalar(
        select(Reservation).where(Reservation.reservation_code == reservation_code.strip().upper())
    )
    if res is None:
        raise EntityNotFoundError(f"Reservation {reservation_code} not found")
    if res.status != ReservationStatus.CONFIRMED:
        raise InvalidStateTransitionError(f"Reservation {res.reservation_code} is already {res.status.value}")

    res.status = ReservationStatus.CANCELLED
    slot = db.scalar(
        select(ParkingSlot).options(joinedload(ParkingSlot.floor)).where(ParkingSlot.id == res.slot_id)
    )
    if slot and slot.status == SlotStatus.RESERVED:
        slot.status = SlotStatus.AVAILABLE

    db.commit()
    db.refresh(res)
    return _res_to_out(res, slot)


def check_in_reservation(
    db: Session, reservation_code: str, entry_gate_code: str = "GATE-IN-N"
) -> CheckInResponse:
    """Convert a confirmed reservation into an active parking ticket."""
    res = db.scalar(
        select(Reservation).where(Reservation.reservation_code == reservation_code.strip().upper())
    )
    if res is None:
        raise EntityNotFoundError(f"Reservation {reservation_code} not found")
    if res.status != ReservationStatus.CONFIRMED:
        raise InvalidStateTransitionError(f"Reservation {res.reservation_code} cannot check in ({res.status.value})")

    req = VehicleCheckInRequest(
        vehicle_tag=res.vehicle_tag,
        vehicle_category=res.vehicle_category,
        entry_gate_code=entry_gate_code,
        reservation_code=res.reservation_code,
        needs_ev_charger=res.requires_ev,
        start_ev_charging=res.requires_ev,
    )
    return check_in_vehicle(db, req)


def expire_stale_reservations(db: Session) -> int:
    """Expire confirmed reservations whose end_time has passed and release slots."""
    now = datetime.now(timezone.utc)
    stale = db.scalars(
        select(Reservation).where(
            Reservation.status == ReservationStatus.CONFIRMED,
            Reservation.end_time < now,
        )
    ).all()
    count = 0
    for res in stale:
        res.status = ReservationStatus.EXPIRED
        slot = db.get(ParkingSlot, res.slot_id)
        if slot and slot.status == SlotStatus.RESERVED:
            slot.status = SlotStatus.AVAILABLE
        count += 1
    if count:
        db.commit()
    return count
