"""Unit tests for multi-floor slot allocation engine and dynamic pricing engine."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import SlotStatus, SlotType, VehicleCategory
from app.db.models import Floor, ParkingSlot
from app.schemas.parking import AllocationCriteria
from app.services.allocation_engine import is_slot_compatible, rank_available_slots, select_best_slot
from app.services.pricing_engine import calculate_parking_fee


def test_van_clearance_rejects_low_basement(db_session: Session):
    b2 = db_session.scalar(select(Floor).where(Floor.code == "B2"))
    assert b2 is not None
    assert b2.height_clearance_cm == 230

    b2_slot = db_session.scalar(select(ParkingSlot).where(ParkingSlot.floor_id == b2.id))
    assert b2_slot is not None
    assert is_slot_compatible(VehicleCategory.VAN, b2_slot, b2) is False


def test_ev_allocation_prefers_ev_charger_bays(db_session: Session):
    recs = rank_available_slots(
        db_session,
        AllocationCriteria(
            vehicle_category=VehicleCategory.EV,
            needs_ev_charger=True,
            prefer_near_elevator=True,
        ),
        limit=5,
    )
    assert len(recs) >= 1
    for rec in recs:
        assert rec.has_ev_charger is True
        assert rec.slot_type == SlotType.EV_CHARGING


def test_accessible_allocation_prioritizes_accessible_bays(db_session: Session):
    best = select_best_slot(
        db_session,
        AllocationCriteria(
            vehicle_category=VehicleCategory.ACCESSIBLE,
            prefer_near_elevator=True,
        ),
    )
    assert best.slot_type == SlotType.ACCESSIBLE


def test_preferred_floor_influences_ranking(db_session: Session):
    l2 = db_session.scalar(select(Floor).where(Floor.code == "L2"))
    assert l2 is not None
    best = select_best_slot(
        db_session,
        AllocationCriteria(
            vehicle_category=VehicleCategory.SEDAN,
            preferred_floor_id=l2.id,
        ),
    )
    assert best.floor_id == l2.id


def test_pricing_grace_period_zero_parking_fee(db_session: Session):
    now = datetime.now(timezone.utc)
    bd = calculate_parking_fee(
        db_session,
        vehicle_category=VehicleCategory.SEDAN,
        entry_time=now - timedelta(minutes=10),
        exit_time=now,
        ev_kwh_consumed=0.0,
    )
    assert bd.grace_applied is True
    assert bd.base_fee == 0.0
    assert bd.total_fee == 0.0


def test_pricing_peak_surge_ev_and_discount(db_session: Session):
    now = datetime.now(timezone.utc)
    bd = calculate_parking_fee(
        db_session,
        vehicle_category=VehicleCategory.EV,
        entry_time=now - timedelta(minutes=125),  # 2.5 billable hours
        exit_time=now,
        zone_multiplier=1.0,
        ev_kwh_consumed=20.0,
        discount_pct=25.0,
        force_peak=True,
        force_surge=True,
        force_weekend=False,
    )
    assert bd.grace_applied is False
    assert bd.billable_hours == 2.5
    assert bd.peak_applied is True
    assert bd.surge_applied is True
    assert bd.ev_energy_fee > 0.0
    assert bd.discount_amount > 0.0
    assert bd.total_fee == round(bd.base_fee + bd.surge_fee - bd.discount_amount + bd.ev_energy_fee, 2)


def test_pricing_daily_max_cap_applies(db_session: Session):
    now = datetime.now(timezone.utc)
    bd = calculate_parking_fee(
        db_session,
        vehicle_category=VehicleCategory.COMPACT,
        entry_time=now - timedelta(hours=18),
        exit_time=now,
        force_peak=True,
        force_surge=True,
    )
    assert bd.daily_cap_applied is True
    assert round(bd.base_fee + bd.surge_fee, 2) <= 28.0


def test_pricing_lost_ticket_fixed_fee(db_session: Session):
    now = datetime.now(timezone.utc)
    bd = calculate_parking_fee(
        db_session,
        vehicle_category=VehicleCategory.SEDAN,
        entry_time=now - timedelta(minutes=45),
        exit_time=now,
        lost_ticket=True,
    )
    assert bd.base_fee == 45.0
    assert bd.total_fee == 45.0
