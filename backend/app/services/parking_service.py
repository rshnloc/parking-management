"""Core parking lifecycle service: check-in, relocation, checkout quote, settlement, and passes."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from sqlalchemy import desc, select
from sqlalchemy.orm import Session, joinedload

from app.core.enums import (
    AlertSeverity,
    ChargerStatus,
    GateDirection,
    GateStatus,
    PassTier,
    ReservationStatus,
    SlotStatus,
    TelemetryEventType,
    TicketStatus,
)
from app.core.exceptions import (
    EntityNotFoundError,
    InvalidStateTransitionError,
    MaintenanceLockError,
    SlotUnavailableError,
)
from app.db.models import (
    Gate,
    ParkingPass,
    ParkingSlot,
    ParkingTicket,
    Reservation,
)
from app.schemas.parking import (
    AllocationCriteria,
    CheckInResponse,
    CheckoutQuoteOut,
    ParkingPassCreate,
    RelocateSlotRequest,
    SlotRecommendation,
    TicketOut,
    VehicleCheckInRequest,
    VehicleCheckoutRequest,
)
from app.services.allocation_engine import is_slot_compatible, rank_available_slots, select_best_slot
from app.services.ev_service import rebalance_floor_ev_load
from app.services.pricing_engine import calculate_parking_fee
from app.services.telemetry_service import record_telemetry


def _generate_ticket_code() -> str:
    now = datetime.now(timezone.utc)
    suffix = uuid.uuid4().hex[:6].upper()
    return f"TKT-{now.strftime('%Y%m%d')}-{suffix}"


def _ticket_to_out(ticket: ParkingTicket, slot: Optional[ParkingSlot] = None) -> TicketOut:
    slot_obj = slot
    floor_code = slot_obj.floor.code if slot_obj and slot_obj.floor else None
    zone_code = slot_obj.zone.code if slot_obj and slot_obj.zone else None
    return TicketOut(
        id=ticket.id,
        ticket_code=ticket.ticket_code,
        vehicle_tag=ticket.vehicle_tag,
        vehicle_category=ticket.vehicle_category,
        slot_id=ticket.slot_id,
        slot_code=slot_obj.slot_code if slot_obj else None,
        floor_code=floor_code,
        zone_code=zone_code,
        entry_gate_id=ticket.entry_gate_id,
        exit_gate_id=ticket.exit_gate_id,
        pass_id=ticket.pass_id,
        reservation_id=ticket.reservation_id,
        status=ticket.status,
        entry_time=ticket.entry_time,
        exit_time=ticket.exit_time,
        duration_minutes=ticket.duration_minutes,
        base_fee=ticket.base_fee,
        surge_fee=ticket.surge_fee,
        ev_energy_fee=ticket.ev_energy_fee,
        discount_amount=ticket.discount_amount,
        total_fee=ticket.total_fee,
        ev_kwh_consumed=ticket.ev_kwh_consumed,
        payment_method=ticket.payment_method,
        is_simulated=ticket.is_simulated,
    )


def recommend_slots(db: Session, criteria: AllocationCriteria, limit: int = 5) -> List[SlotRecommendation]:
    """Preview ranked candidate slots without mutating state."""
    return rank_available_slots(db, criteria, limit=limit)


def check_in_vehicle(
    db: Session,
    req: VehicleCheckInRequest,
    *,
    is_simulated: bool = False,
) -> CheckInResponse:
    """Admit a vehicle through an entry gate, assign a compatible slot, and issue a ticket."""
    normalized_tag = req.vehicle_tag.strip().upper()

    # Prevent duplicate active sessions for the same synthetic vehicle tag
    existing_active = db.scalar(
        select(ParkingTicket).where(
            ParkingTicket.vehicle_tag == normalized_tag,
            ParkingTicket.status == TicketStatus.ACTIVE,
        )
    )
    if existing_active is not None:
        raise InvalidStateTransitionError(
            f"Vehicle tag {normalized_tag} already has active ticket {existing_active.ticket_code}"
        )

    gate = db.scalar(select(Gate).where(Gate.gate_code == req.entry_gate_code))
    if gate is None:
        gate = db.scalar(
            select(Gate).where(Gate.direction.in_([GateDirection.ENTRY, GateDirection.BI_DIRECTIONAL]))
        )
    if gate is None:
        raise EntityNotFoundError("No operational entry gate available")
    if gate.status == GateStatus.LOCKED:
        raise MaintenanceLockError(f"Entry gate {gate.gate_code} is locked")

    # Resolve optional pass
    parking_pass: Optional[ParkingPass] = None
    if req.pass_code:
        parking_pass = db.scalar(
            select(ParkingPass).where(
                ParkingPass.pass_code == req.pass_code.strip().upper(),
                ParkingPass.is_active.is_(True),
            )
        )
    if parking_pass is None:
        parking_pass = db.scalar(
            select(ParkingPass).where(
                ParkingPass.vehicle_tag == normalized_tag,
                ParkingPass.is_active.is_(True),
            )
        )

    # Resolve optional reservation
    reservation: Optional[Reservation] = None
    if req.reservation_code:
        reservation = db.scalar(
            select(Reservation).where(
                Reservation.reservation_code == req.reservation_code.strip().upper(),
                Reservation.status == ReservationStatus.CONFIRMED,
            )
        )
        if reservation is None:
            raise EntityNotFoundError(f"Confirmed reservation {req.reservation_code} not found")

    # Determine slot assignment
    recommendation: SlotRecommendation
    if reservation is not None:
        slot = db.scalar(
            select(ParkingSlot)
            .options(joinedload(ParkingSlot.floor), joinedload(ParkingSlot.zone), joinedload(ParkingSlot.charger))
            .where(ParkingSlot.id == reservation.slot_id)
        )
        if slot is None:
            raise EntityNotFoundError("Reserved slot missing")
        if slot.status not in (SlotStatus.RESERVED, SlotStatus.AVAILABLE):
            raise SlotUnavailableError(f"Reserved slot {slot.slot_code} is currently {slot.status.value}")
        recommendation = SlotRecommendation(
            slot_id=slot.id,
            slot_code=slot.slot_code,
            floor_id=slot.floor.id,
            floor_code=slot.floor.code,
            zone_code=slot.zone.code,
            slot_type=slot.slot_type,
            has_ev_charger=slot.has_ev_charger,
            is_covered=slot.is_covered,
            distance_to_elevator_m=slot.distance_to_elevator_m,
            distance_to_exit_m=slot.distance_to_exit_m,
            score=100.0,
            reasons=[f"Reservation {reservation.reservation_code} honor"],
        )
        reservation.status = ReservationStatus.CHECKED_IN
        reservation.checked_in_at = datetime.now(timezone.utc)
    elif req.slot_id is not None:
        slot = db.scalar(
            select(ParkingSlot)
            .options(joinedload(ParkingSlot.floor), joinedload(ParkingSlot.zone), joinedload(ParkingSlot.charger))
            .where(ParkingSlot.id == req.slot_id)
        )
        if slot is None:
            raise EntityNotFoundError(f"Slot {req.slot_id} not found")
        if slot.status != SlotStatus.AVAILABLE:
            raise SlotUnavailableError(f"Slot {slot.slot_code} is {slot.status.value}")
        if not is_slot_compatible(req.vehicle_category, slot, slot.floor):
            raise InvalidStateTransitionError(
                f"Slot {slot.slot_code} ({slot.slot_type.value}) is incompatible with {req.vehicle_category.value}"
            )
        recommendation = SlotRecommendation(
            slot_id=slot.id,
            slot_code=slot.slot_code,
            floor_id=slot.floor.id,
            floor_code=slot.floor.code,
            zone_code=slot.zone.code,
            slot_type=slot.slot_type,
            has_ev_charger=slot.has_ev_charger,
            is_covered=slot.is_covered,
            distance_to_elevator_m=slot.distance_to_elevator_m,
            distance_to_exit_m=slot.distance_to_exit_m,
            score=95.0,
            reasons=["Manual operator assignment"],
        )
    else:
        preferred_fid = req.preferred_floor_id or (parking_pass.preferred_floor_id if parking_pass else None)
        criteria = AllocationCriteria(
            vehicle_category=req.vehicle_category,
            preferred_floor_id=preferred_fid,
            prefer_near_elevator=req.prefer_near_elevator,
            prefer_near_exit=req.prefer_near_exit,
            needs_ev_charger=req.needs_ev_charger,
            needs_covered=req.needs_covered,
        )
        recommendation = select_best_slot(db, criteria)
        slot = db.scalar(
            select(ParkingSlot)
            .options(joinedload(ParkingSlot.floor), joinedload(ParkingSlot.zone), joinedload(ParkingSlot.charger))
            .where(ParkingSlot.id == recommendation.slot_id)
        )
        assert slot is not None

    now = datetime.now(timezone.utc)
    tcode = _generate_ticket_code()

    slot.status = SlotStatus.OCCUPIED
    slot.last_occupied_at = now

    ticket = ParkingTicket(
        ticket_code=tcode,
        vehicle_tag=normalized_tag,
        vehicle_category=req.vehicle_category,
        slot_id=slot.id,
        entry_gate_id=gate.id,
        pass_id=parking_pass.id if parking_pass else None,
        reservation_id=reservation.id if reservation else None,
        status=TicketStatus.ACTIVE,
        entry_time=now,
        is_simulated=is_simulated,
    )
    db.add(ticket)

    if parking_pass:
        parking_pass.monthly_entries += 1

    gate.barrier_cycles += 1
    gate.last_triggered_at = now

    if (req.start_ev_charging or req.needs_ev_charger) and slot.has_ev_charger and slot.charger:
        if slot.charger.status != ChargerStatus.OFFLINE:
            slot.charger.status = ChargerStatus.CHARGING
            slot.charger.allocated_power_kw = slot.charger.max_power_kw
            slot.charger.session_kwh = 0.0
            slot.charger.active_ticket_code = tcode
            db.flush()
            rebalance_floor_ev_load(db, slot.floor_id)

    record_telemetry(
        db,
        TelemetryEventType.VEHICLE_ENTERED,
        f"{normalized_tag} ({req.vehicle_category.value}) entered {gate.gate_code} -> {slot.slot_code}",
        severity=AlertSeverity.INFO,
        floor_id=slot.floor_id,
        slot_id=slot.id,
        gate_id=gate.id,
        ticket_code=tcode,
        metadata={"floor_code": slot.floor.code, "slot_code": slot.slot_code},
    )

    db.commit()
    db.refresh(ticket)
    return CheckInResponse(
        ticket=_ticket_to_out(ticket, slot),
        recommendation=recommendation,
        gate_opened=gate.gate_code,
    )


def _get_ticket_with_slot(db: Session, ticket_code: str) -> tuple[ParkingTicket, ParkingSlot]:
    ticket = db.scalar(
        select(ParkingTicket).where(ParkingTicket.ticket_code == ticket_code.strip().upper())
    )
    if ticket is None:
        raise EntityNotFoundError(f"Ticket {ticket_code} not found")
    slot = db.scalar(
        select(ParkingSlot)
        .options(joinedload(ParkingSlot.floor), joinedload(ParkingSlot.zone), joinedload(ParkingSlot.charger))
        .where(ParkingSlot.id == ticket.slot_id)
    )
    if slot is None:
        raise EntityNotFoundError(f"Slot for ticket {ticket_code} not found")
    return ticket, slot


def get_checkout_quote(
    db: Session, ticket_code: str, *, lost_ticket: bool = False
) -> CheckoutQuoteOut:
    """Preview itemized parking fees for an active ticket before checkout."""
    ticket, slot = _get_ticket_with_slot(db, ticket_code)
    if ticket.status != TicketStatus.ACTIVE:
        raise InvalidStateTransitionError(f"Ticket {ticket.ticket_code} is already {ticket.status.value}")

    discount_pct = 0.0
    if ticket.pass_id:
        p = db.get(ParkingPass, ticket.pass_id)
        if p and p.is_active:
            discount_pct = p.discount_pct

    ev_kwh = ticket.ev_kwh_consumed
    if slot.charger and slot.charger.active_ticket_code == ticket.ticket_code:
        ev_kwh = max(ev_kwh, slot.charger.session_kwh)

    now = datetime.now(timezone.utc)
    breakdown = calculate_parking_fee(
        db,
        vehicle_category=ticket.vehicle_category,
        entry_time=ticket.entry_time,
        exit_time=now,
        zone_multiplier=slot.zone.base_hourly_multiplier,
        ev_kwh_consumed=ev_kwh,
        discount_pct=discount_pct,
        lost_ticket=lost_ticket,
    )
    return CheckoutQuoteOut(ticket=_ticket_to_out(ticket, slot), breakdown=breakdown)


def checkout_vehicle(
    db: Session, ticket_code: str, req: VehicleCheckoutRequest
) -> CheckoutQuoteOut:
    """Settle parking fee, release bay and EV charger, and trigger exit barrier."""
    ticket, slot = _get_ticket_with_slot(db, ticket_code)
    if ticket.status != TicketStatus.ACTIVE:
        raise InvalidStateTransitionError(f"Ticket {ticket.ticket_code} is already {ticket.status.value}")

    gate = db.scalar(select(Gate).where(Gate.gate_code == req.exit_gate_code))
    if gate is None:
        gate = db.scalar(
            select(Gate).where(Gate.direction.in_([GateDirection.EXIT, GateDirection.BI_DIRECTIONAL]))
        )
    if gate is None:
        raise EntityNotFoundError("No operational exit gate available")
    if gate.status == GateStatus.LOCKED:
        raise MaintenanceLockError(f"Exit gate {gate.gate_code} is locked")

    quote = get_checkout_quote(db, ticket.ticket_code, lost_ticket=req.lost_ticket)
    bd = quote.breakdown
    now = datetime.now(timezone.utc)

    ticket.exit_time = now
    ticket.exit_gate_id = gate.id
    ticket.duration_minutes = bd.duration_minutes
    ticket.base_fee = bd.base_fee
    ticket.surge_fee = bd.surge_fee
    ticket.ev_energy_fee = bd.ev_energy_fee
    ticket.discount_amount = bd.discount_amount
    ticket.total_fee = bd.total_fee
    ticket.ev_kwh_consumed = bd.ev_kwh_consumed
    ticket.payment_method = req.payment_method
    ticket.status = TicketStatus.LOST_SETTLED if req.lost_ticket else TicketStatus.COMPLETED

    slot.status = SlotStatus.AVAILABLE
    if slot.charger and slot.charger.active_ticket_code == ticket.ticket_code:
        slot.charger.status = ChargerStatus.IDLE
        slot.charger.allocated_power_kw = 0.0
        slot.charger.session_kwh = 0.0
        slot.charger.active_ticket_code = None
        db.flush()
        rebalance_floor_ev_load(db, slot.floor_id)

    gate.barrier_cycles += 1
    gate.last_triggered_at = now

    record_telemetry(
        db,
        TelemetryEventType.VEHICLE_EXITED,
        f"{ticket.vehicle_tag} exited {gate.gate_code} from {slot.slot_code} (${bd.total_fee:.2f})",
        severity=AlertSeverity.INFO,
        floor_id=slot.floor_id,
        slot_id=slot.id,
        gate_id=gate.id,
        ticket_code=ticket.ticket_code,
        metadata={"total_fee": bd.total_fee, "duration_minutes": bd.duration_minutes},
    )

    db.commit()
    db.refresh(ticket)
    return CheckoutQuoteOut(ticket=_ticket_to_out(ticket, slot), breakdown=bd)


def relocate_ticket_slot(
    db: Session, ticket_code: str, req: RelocateSlotRequest
) -> TicketOut:
    """Move an active parked vehicle from its current slot to a new available compatible slot."""
    ticket, old_slot = _get_ticket_with_slot(db, ticket_code)
    if ticket.status != TicketStatus.ACTIVE:
        raise InvalidStateTransitionError(f"Cannot relocate non-active ticket {ticket.ticket_code}")

    new_slot = db.scalar(
        select(ParkingSlot)
        .options(joinedload(ParkingSlot.floor), joinedload(ParkingSlot.zone), joinedload(ParkingSlot.charger))
        .where(ParkingSlot.id == req.target_slot_id)
    )
    if new_slot is None:
        raise EntityNotFoundError(f"Target slot {req.target_slot_id} not found")
    if new_slot.status != SlotStatus.AVAILABLE:
        raise SlotUnavailableError(f"Target slot {new_slot.slot_code} is {new_slot.status.value}")
    if not is_slot_compatible(ticket.vehicle_category, new_slot, new_slot.floor):
        raise InvalidStateTransitionError(
            f"Target slot {new_slot.slot_code} is incompatible with {ticket.vehicle_category.value}"
        )

    # Release old slot & charger
    old_slot.status = SlotStatus.AVAILABLE
    if old_slot.charger and old_slot.charger.active_ticket_code == ticket.ticket_code:
        old_slot.charger.status = ChargerStatus.IDLE
        old_slot.charger.allocated_power_kw = 0.0
        old_slot.charger.active_ticket_code = None
        db.flush()
        rebalance_floor_ev_load(db, old_slot.floor_id)

    # Occupy new slot
    new_slot.status = SlotStatus.OCCUPIED
    new_slot.last_occupied_at = datetime.now(timezone.utc)
    ticket.slot_id = new_slot.id

    record_telemetry(
        db,
        TelemetryEventType.SLOT_RELOCATED,
        f"Ticket {ticket.ticket_code} relocated {old_slot.slot_code} -> {new_slot.slot_code}",
        severity=AlertSeverity.INFO,
        floor_id=new_slot.floor_id,
        slot_id=new_slot.id,
        ticket_code=ticket.ticket_code,
    )
    db.commit()
    db.refresh(ticket)
    return _ticket_to_out(ticket, new_slot)


def list_tickets(
    db: Session,
    *,
    status: Optional[TicketStatus] = None,
    search: Optional[str] = None,
    limit: int = 100,
) -> List[TicketOut]:
    """List parking tickets sorted newest first."""
    stmt = select(ParkingTicket)
    if status is not None:
        stmt = stmt.where(ParkingTicket.status == status)
    if search:
        term = f"%{search.strip().upper()}%"
        stmt = stmt.where(
            (ParkingTicket.ticket_code.ilike(term)) | (ParkingTicket.vehicle_tag.ilike(term))
        )
    stmt = stmt.order_by(desc(ParkingTicket.entry_time), desc(ParkingTicket.id)).limit(limit)
    tickets = list(db.scalars(stmt).all())
    if not tickets:
        return []

    slot_ids = {t.slot_id for t in tickets}
    slots = db.scalars(
        select(ParkingSlot)
        .options(joinedload(ParkingSlot.floor), joinedload(ParkingSlot.zone))
        .where(ParkingSlot.id.in_(slot_ids))
    ).all()
    slot_map = {s.id: s for s in slots}
    return [_ticket_to_out(t, slot_map.get(t.slot_id)) for t in tickets]


def list_passes(db: Session) -> List[ParkingPass]:
    """Return all anonymous facility parking passes."""
    return list(db.scalars(select(ParkingPass).order_by(ParkingPass.pass_code)).all())


def create_pass(db: Session, req: ParkingPassCreate) -> ParkingPass:
    """Issue a new anonymous facility pass (no PII)."""
    default_discounts = {
        PassTier.COMMUTER: 20.0,
        PassTier.EV_PRIORITY: 25.0,
        PassTier.FLEET: 30.0,
        PassTier.ALL_ACCESS: 35.0,
    }
    normalized_tag = req.vehicle_tag.strip().upper()
    existing = db.scalar(select(ParkingPass).where(ParkingPass.vehicle_tag == normalized_tag))
    if existing:
        raise InvalidStateTransitionError(f"Vehicle tag {normalized_tag} already holds pass {existing.pass_code}")

    now = datetime.now(timezone.utc)
    pcode = f"PASS-{uuid.uuid4().hex[:5].upper()}"
    new_pass = ParkingPass(
        pass_code=pcode,
        tier=req.tier,
        vehicle_tag=normalized_tag,
        vehicle_category=req.vehicle_category,
        discount_pct=req.discount_pct if req.discount_pct is not None else default_discounts[req.tier],
        preferred_floor_id=req.preferred_floor_id,
        is_active=True,
        valid_from=now,
        valid_until=now + timedelta(days=req.valid_days),
        monthly_entries=0,
    )
    db.add(new_pass)
    db.commit()
    db.refresh(new_pass)
    return new_pass


def toggle_pass_status(db: Session, pass_id: int) -> ParkingPass:
    """Enable or suspend an anonymous facility pass."""
    p = db.get(ParkingPass, pass_id)
    if p is None:
        raise EntityNotFoundError(f"Pass {pass_id} not found")
    p.is_active = not p.is_active
    db.commit()
    db.refresh(p)
    return p
