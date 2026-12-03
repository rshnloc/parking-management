"""Dynamic multi-tier pricing engine with surge, peak, EV kWh, pass discount, and daily cap."""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.enums import SlotStatus, VehicleCategory
from app.core.exceptions import EntityNotFoundError
from app.db.models import ParkingSlot, PricingRule
from app.schemas.operations import FeeEstimateRequest
from app.schemas.parking import FeeBreakdown


def get_facility_occupancy_ratio(db: Session) -> float:
    """Compute current facility-wide occupancy ratio across active slots."""
    total = db.scalar(select(func.count(ParkingSlot.id))) or 0
    if total == 0:
        return 0.0
    occupied = (
        db.scalar(
            select(func.count(ParkingSlot.id)).where(
                ParkingSlot.status.in_([SlotStatus.OCCUPIED, SlotStatus.RESERVED])
            )
        )
        or 0
    )
    return occupied / total


def get_pricing_rule(db: Session, vehicle_category: VehicleCategory) -> PricingRule:
    """Retrieve the pricing rule for a specific vehicle category."""
    rule = db.scalar(
        select(PricingRule).where(PricingRule.vehicle_category == vehicle_category)
    )
    if rule is None:
        raise EntityNotFoundError(f"Pricing rule not found for {vehicle_category.value}")
    return rule


def calculate_parking_fee(
    db: Session,
    *,
    vehicle_category: VehicleCategory,
    entry_time: datetime,
    exit_time: datetime,
    zone_multiplier: float = 1.0,
    ev_kwh_consumed: float = 0.0,
    discount_pct: float = 0.0,
    lost_ticket: bool = False,
    force_peak: Optional[bool] = None,
    force_surge: Optional[bool] = None,
    force_weekend: Optional[bool] = None,
) -> FeeBreakdown:
    """Compute an itemized parking fee breakdown."""
    rule = get_pricing_rule(db, vehicle_category)

    if entry_time.tzinfo is None:
        entry_time = entry_time.replace(tzinfo=timezone.utc)
    if exit_time.tzinfo is None:
        exit_time = exit_time.replace(tzinfo=timezone.utc)

    elapsed_seconds = max(0.0, (exit_time - entry_time).total_seconds())
    duration_minutes = max(1, int(math.ceil(elapsed_seconds / 60.0)))
    occupancy_ratio = get_facility_occupancy_ratio(db)

    if lost_ticket:
        ev_energy_fee = round(ev_kwh_consumed * rule.ev_kwh_rate, 2)
        total = round(settings.lost_ticket_fee + ev_energy_fee, 2)
        return FeeBreakdown(
            duration_minutes=duration_minutes,
            billable_hours=round(duration_minutes / 60.0, 2),
            hourly_rate=rule.hourly_rate,
            grace_applied=False,
            peak_applied=False,
            surge_applied=False,
            weekend_applied=False,
            occupancy_ratio=round(occupancy_ratio, 3),
            base_fee=settings.lost_ticket_fee,
            surge_fee=0.0,
            ev_kwh_consumed=round(ev_kwh_consumed, 2),
            ev_energy_fee=ev_energy_fee,
            discount_amount=0.0,
            daily_cap_applied=False,
            total_fee=total,
            currency=settings.currency,
        )

    ev_energy_fee = round(max(0.0, ev_kwh_consumed) * rule.ev_kwh_rate, 2)

    # Grace period check
    if duration_minutes <= rule.grace_minutes:
        return FeeBreakdown(
            duration_minutes=duration_minutes,
            billable_hours=0.0,
            hourly_rate=rule.hourly_rate,
            grace_applied=True,
            peak_applied=False,
            surge_applied=False,
            weekend_applied=False,
            occupancy_ratio=round(occupancy_ratio, 3),
            base_fee=0.0,
            surge_fee=0.0,
            ev_kwh_consumed=round(ev_kwh_consumed, 2),
            ev_energy_fee=ev_energy_fee,
            discount_amount=0.0,
            daily_cap_applied=False,
            total_fee=ev_energy_fee,
            currency=settings.currency,
        )

    # Bill in 30-minute increments after grace period (minimum 1.0 hour)
    billable_hours = max(1.0, math.ceil(duration_minutes / 30.0) * 0.5)
    raw_base = billable_hours * rule.hourly_rate * zone_multiplier

    # Multipliers
    is_peak = (
        force_peak
        if force_peak is not None
        else (settings.peak_hours_start <= entry_time.hour < settings.peak_hours_end)
    )
    is_weekend = (
        force_weekend
        if force_weekend is not None
        else (entry_time.weekday() >= 5)
    )
    is_surge = (
        force_surge
        if force_surge is not None
        else (occupancy_ratio >= settings.surge_occupancy_threshold)
    )

    peak_extra = raw_base * (rule.peak_multiplier - 1.0) if (is_peak and rule.is_active) else 0.0
    weekend_extra = raw_base * (rule.weekend_multiplier - 1.0) if (is_weekend and rule.is_active) else 0.0
    surge_extra = raw_base * (rule.surge_multiplier - 1.0) if (is_surge and rule.is_active) else 0.0

    base_fee = round(raw_base + weekend_extra, 2)
    surge_fee = round(peak_extra + surge_extra, 2)

    # Daily cap per 24-hour window on parking portion (excluding EV electricity)
    days = max(1, math.ceil(duration_minutes / 1440.0))
    max_allowed_parking = rule.daily_max * days
    parking_subtotal = base_fee + surge_fee
    daily_cap_applied = False
    if parking_subtotal > max_allowed_parking:
        daily_cap_applied = True
        scale = max_allowed_parking / parking_subtotal
        base_fee = round(base_fee * scale, 2)
        surge_fee = round(max_allowed_parking - base_fee, 2)
        parking_subtotal = max_allowed_parking

    discount_amount = round(parking_subtotal * (max(0.0, min(discount_pct, 100.0)) / 100.0), 2)
    total_fee = round(max(0.0, parking_subtotal - discount_amount + ev_energy_fee), 2)

    return FeeBreakdown(
        duration_minutes=duration_minutes,
        billable_hours=billable_hours,
        hourly_rate=rule.hourly_rate,
        grace_applied=False,
        peak_applied=is_peak,
        surge_applied=is_surge,
        weekend_applied=is_weekend,
        occupancy_ratio=round(occupancy_ratio, 3),
        base_fee=base_fee,
        surge_fee=surge_fee,
        ev_kwh_consumed=round(ev_kwh_consumed, 2),
        ev_energy_fee=ev_energy_fee,
        discount_amount=discount_amount,
        daily_cap_applied=daily_cap_applied,
        total_fee=total_fee,
        currency=settings.currency,
    )


def estimate_fee(db: Session, req: FeeEstimateRequest) -> FeeBreakdown:
    """Stateless fee simulator endpoint helper."""
    now = datetime.now(timezone.utc)
    from datetime import timedelta

    entry = now - timedelta(minutes=req.duration_minutes)
    return calculate_parking_fee(
        db,
        vehicle_category=req.vehicle_category,
        entry_time=entry,
        exit_time=now,
        zone_multiplier=req.zone_multiplier,
        ev_kwh_consumed=req.ev_kwh_consumed,
        discount_pct=req.discount_pct,
        force_peak=req.simulate_peak,
        force_surge=req.simulate_surge,
        force_weekend=req.simulate_weekend,
    )
