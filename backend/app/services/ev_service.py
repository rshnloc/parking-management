"""EV charger control and per-floor power budget load-balancing service."""

from __future__ import annotations

from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.enums import AlertSeverity, ChargerStatus, SlotStatus, TelemetryEventType
from app.core.exceptions import EntityNotFoundError, InvalidStateTransitionError, MaintenanceLockError
from app.db.models import EVCharger, Floor, ParkingSlot
from app.schemas.operations import EVChargeActionRequest, EVChargerOut, EVFloorLoadOut
from app.services.telemetry_service import record_telemetry


def _charger_to_out(charger: EVCharger) -> EVChargerOut:
    slot = charger.slot
    floor = slot.floor
    return EVChargerOut(
        id=charger.id,
        slot_id=slot.id,
        slot_code=slot.slot_code,
        floor_id=floor.id,
        floor_code=floor.code,
        charger_code=charger.charger_code,
        connector_type=charger.connector_type,
        max_power_kw=charger.max_power_kw,
        allocated_power_kw=charger.allocated_power_kw,
        status=charger.status,
        energy_delivered_kwh=round(charger.energy_delivered_kwh, 2),
        session_kwh=round(charger.session_kwh, 2),
        current_soc_pct=charger.current_soc_pct,
        target_soc_pct=charger.target_soc_pct,
        temperature_c=round(charger.temperature_c, 1),
        active_ticket_code=charger.active_ticket_code,
    )


def list_ev_chargers(db: Session, floor_id: Optional[int] = None) -> List[EVChargerOut]:
    """List all EV chargers with floor and slot metadata."""
    stmt = select(EVCharger).options(
        joinedload(EVCharger.slot).joinedload(ParkingSlot.floor)
    )
    chargers = db.scalars(stmt).all()
    if floor_id is not None:
        chargers = [c for c in chargers if c.slot.floor_id == floor_id]
    chargers.sort(key=lambda c: c.charger_code)
    return [_charger_to_out(c) for c in chargers]


def get_floor_ev_loads(db: Session) -> List[EVFloorLoadOut]:
    """Compute EV power utilization against each floor's kW transformer budget."""
    floors = db.scalars(select(Floor).order_by(Floor.level_order)).all()
    chargers = db.scalars(
        select(EVCharger).options(joinedload(EVCharger.slot))
    ).all()

    by_floor: dict[int, List[EVCharger]] = {}
    for ch in chargers:
        by_floor.setdefault(ch.slot.floor_id, []).append(ch)

    result: List[EVFloorLoadOut] = []
    for f in floors:
        f_chargers = by_floor.get(f.id, [])
        if not f_chargers:
            continue
        allocated = round(sum(c.allocated_power_kw for c in f_chargers), 1)
        active = sum(
            1 for c in f_chargers if c.status in (ChargerStatus.CHARGING, ChargerStatus.THROTTLED)
        )
        util_pct = round((allocated / f.ev_power_budget_kw) * 100.0, 1) if f.ev_power_budget_kw > 0 else 0.0
        result.append(
            EVFloorLoadOut(
                floor_id=f.id,
                floor_code=f.code,
                floor_name=f.name,
                power_budget_kw=f.ev_power_budget_kw,
                allocated_kw=allocated,
                utilization_pct=util_pct,
                active_chargers=active,
                total_chargers=len(f_chargers),
            )
        )
    return result


def rebalance_floor_ev_load(db: Session, floor_id: int) -> None:
    """Dynamically throttle active chargers if floor demand exceeds power budget."""
    floor = db.get(Floor, floor_id)
    if floor is None:
        return
    chargers = db.scalars(
        select(EVCharger)
        .join(ParkingSlot, EVCharger.slot_id == ParkingSlot.id)
        .where(
            ParkingSlot.floor_id == floor_id,
            EVCharger.status.in_([ChargerStatus.CHARGING, ChargerStatus.THROTTLED]),
        )
    ).all()
    if not chargers:
        return

    total_requested = sum(c.max_power_kw for c in chargers)
    if total_requested <= floor.ev_power_budget_kw:
        for c in chargers:
            c.allocated_power_kw = round(c.max_power_kw, 1)
            c.status = ChargerStatus.CHARGING
    else:
        ratio = floor.ev_power_budget_kw / total_requested
        for c in chargers:
            c.allocated_power_kw = round(max(3.7, c.max_power_kw * ratio), 1)
            c.status = ChargerStatus.THROTTLED


def start_charger(
    db: Session,
    charger_id: int,
    req: EVChargeActionRequest,
    ticket_code: Optional[str] = None,
) -> EVChargerOut:
    """Activate an EV charger and run floor load balancing."""
    charger = db.scalar(
        select(EVCharger)
        .options(joinedload(EVCharger.slot).joinedload(ParkingSlot.floor))
        .where(EVCharger.id == charger_id)
    )
    if charger is None:
        raise EntityNotFoundError(f"EV Charger {charger_id} not found")

    slot = charger.slot
    if slot.status in (SlotStatus.MAINTENANCE, SlotStatus.FAULT) or charger.status == ChargerStatus.OFFLINE:
        raise MaintenanceLockError(f"Charger {charger.charger_code} is offline for maintenance")

    if slot.status != SlotStatus.OCCUPIED:
        raise InvalidStateTransitionError(
            f"Cannot start charging on {charger.charger_code}: bay {slot.slot_code} is {slot.status.value}"
        )

    desired_kw = min(charger.max_power_kw, req.requested_kw or charger.max_power_kw)
    charger.allocated_power_kw = round(desired_kw, 1)
    charger.status = ChargerStatus.CHARGING
    charger.target_soc_pct = req.target_soc_pct or 90
    if ticket_code:
        charger.active_ticket_code = ticket_code

    db.flush()
    rebalance_floor_ev_load(db, slot.floor_id)
    record_telemetry(
        db,
        TelemetryEventType.EV_CHARGE_STARTED,
        f"Charging initiated on {charger.charger_code} ({charger.allocated_power_kw} kW)",
        severity=AlertSeverity.INFO,
        floor_id=slot.floor_id,
        slot_id=slot.id,
        ticket_code=charger.active_ticket_code,
    )
    db.commit()
    db.refresh(charger)
    return _charger_to_out(charger)


def stop_charger(db: Session, charger_id: int) -> EVChargerOut:
    """Stop an active EV charging session and release floor kW capacity."""
    charger = db.scalar(
        select(EVCharger)
        .options(joinedload(EVCharger.slot).joinedload(ParkingSlot.floor))
        .where(EVCharger.id == charger_id)
    )
    if charger is None:
        raise EntityNotFoundError(f"EV Charger {charger_id} not found")

    slot = charger.slot
    if charger.status in (ChargerStatus.CHARGING, ChargerStatus.THROTTLED):
        charger.status = ChargerStatus.IDLE
        charger.allocated_power_kw = 0.0
        db.flush()
        rebalance_floor_ev_load(db, slot.floor_id)
        record_telemetry(
            db,
            TelemetryEventType.EV_CHARGE_STOPPED,
            f"Charging stopped on {charger.charger_code} ({charger.session_kwh:.2f} kWh session)",
            severity=AlertSeverity.INFO,
            floor_id=slot.floor_id,
            slot_id=slot.id,
            ticket_code=charger.active_ticket_code,
        )
        db.commit()
        db.refresh(charger)
    return _charger_to_out(charger)
