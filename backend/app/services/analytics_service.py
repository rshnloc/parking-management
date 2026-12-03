"""Real-time KPI aggregation, revenue breakdown, 24h trend, and 6h occupancy forecasting."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Dict, List

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.enums import (
    ChargerStatus,
    MaintenanceStatus,
    ReservationStatus,
    SlotStatus,
    TicketStatus,
)
from app.db.models import (
    EVCharger,
    Floor,
    HourlySnapshot,
    MaintenanceTicket,
    ParkingSlot,
    ParkingTicket,
    Reservation,
)
from app.schemas.operations import AnalyticsDashboardOut, ForecastPoint, HourlyMetricPoint


def get_analytics_dashboard(db: Session) -> AnalyticsDashboardOut:
    """Compute live multi-floor operational KPIs, revenue splits, and 6-hour occupancy forecast."""
    floors = db.scalars(
        select(Floor).options(joinedload(Floor.slots)).order_by(Floor.level_order)
    ).unique().all()

    total_slots = 0
    occupied = 0
    available = 0
    reserved = 0
    maintenance = 0
    fault = 0
    occupancy_by_floor: List[Dict[str, object]] = []

    for f in floors:
        f_total = len(f.slots)
        f_occ = sum(1 for s in f.slots if s.status == SlotStatus.OCCUPIED)
        f_avail = sum(1 for s in f.slots if s.status == SlotStatus.AVAILABLE)
        f_res = sum(1 for s in f.slots if s.status == SlotStatus.RESERVED)
        f_maint = sum(1 for s in f.slots if s.status == SlotStatus.MAINTENANCE)
        f_fault = sum(1 for s in f.slots if s.status == SlotStatus.FAULT)

        total_slots += f_total
        occupied += f_occ
        available += f_avail
        reserved += f_res
        maintenance += f_maint
        fault += f_fault

        f_pct = round(((f_occ + f_res) / f_total) * 100.0, 1) if f_total > 0 else 0.0
        occupancy_by_floor.append(
            {
                "floor_id": f.id,
                "floor_code": f.code,
                "floor_name": f.name,
                "total": f_total,
                "occupied": f_occ,
                "available": f_avail,
                "reserved": f_res,
                "maintenance": f_maint + f_fault,
                "occupancy_pct": f_pct,
            }
        )

    occ_ratio = ((occupied + reserved) / total_slots) if total_slots > 0 else 0.0
    occupancy_pct = round(occ_ratio * 100.0, 1)
    surge_active = occ_ratio >= settings.surge_occupancy_threshold

    active_tickets_count = (
        db.scalar(select(func.count(ParkingTicket.id)).where(ParkingTicket.status == TicketStatus.ACTIVE))
        or 0
    )
    active_reservations_count = (
        db.scalar(select(func.count(Reservation.id)).where(Reservation.status == ReservationStatus.CONFIRMED))
        or 0
    )
    open_maintenance_count = (
        db.scalar(
            select(func.count(MaintenanceTicket.id)).where(
                MaintenanceTicket.status.in_([MaintenanceStatus.OPEN, MaintenanceStatus.IN_PROGRESS])
            )
        )
        or 0
    )

    chargers = db.scalars(select(EVCharger)).all()
    ev_total = len(chargers)
    ev_active = sum(1 for c in chargers if c.status in (ChargerStatus.CHARGING, ChargerStatus.THROTTLED))
    ev_power_kw = round(sum(c.allocated_power_kw for c in chargers), 1)

    completed_tickets = db.scalars(
        select(ParkingTicket).where(
            ParkingTicket.status.in_([TicketStatus.COMPLETED, TicketStatus.LOST_SETTLED])
        )
    ).all()

    today_revenue = round(sum(t.total_fee for t in completed_tickets), 2)
    avg_dwell = (
        round(sum(t.duration_minutes for t in completed_tickets) / len(completed_tickets), 1)
        if completed_tickets
        else 0.0
    )

    revenue_by_category: Dict[str, float] = {}
    for t in completed_tickets:
        key = t.vehicle_category.value
        revenue_by_category[key] = round(revenue_by_category.get(key, 0.0) + t.total_fee, 2)

    # Aggregate 24h hourly snapshots across floors
    snapshots = db.scalars(select(HourlySnapshot).order_by(HourlySnapshot.snapshot_hour)).all()
    by_hour: Dict[datetime, List[HourlySnapshot]] = {}
    for s in snapshots:
        by_hour.setdefault(s.snapshot_hour, []).append(s)

    hourly_trend: List[HourlyMetricPoint] = []
    for hour_dt in sorted(by_hour.keys())[-24:]:
        items = by_hour[hour_dt]
        hourly_trend.append(
            HourlyMetricPoint(
                hour_label=hour_dt.strftime("%H:%M"),
                occupied=sum(i.occupied_count for i in items),
                available=sum(i.available_count for i in items),
                reserved=sum(i.reserved_count for i in items),
                ev_charging=sum(i.ev_charging_count for i in items),
                revenue=round(sum(i.revenue_amount for i in items), 2),
                entries=sum(i.entries_count for i in items),
                exits=sum(i.exits_count for i in items),
            )
        )

    # Forecast next 6 hours combining current occupancy momentum with diurnal curve
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    forecast: List[ForecastPoint] = []
    diurnal_offsets = {
        0: -8.0, 1: -12.0, 2: -15.0, 3: -16.0, 4: -14.0, 5: -10.0,
        6: -2.0, 7: 6.0, 8: 12.0, 9: 16.0, 10: 18.0, 11: 20.0,
        12: 22.0, 13: 20.0, 14: 18.0, 15: 15.0, 16: 12.0, 17: 8.0,
        18: 4.0, 19: -1.0, 20: -4.0, 21: -7.0, 22: -9.0, 23: -10.0,
    }
    base_pct = occupancy_pct
    for step in range(1, 7):
        target_dt = now + timedelta(hours=step)
        hod = target_dt.hour
        diurnal = diurnal_offsets.get(hod, 0.0)
        # Blend current level toward diurnal expectation
        blended = max(8.0, min(98.0, round(base_pct * 0.65 + (48.0 + diurnal) * 0.35, 1)))
        band = round(3.0 + step * 1.4, 1)
        forecast.append(
            ForecastPoint(
                hour_label=target_dt.strftime("%H:%M"),
                predicted_occupancy_pct=blended,
                confidence_low_pct=max(0.0, round(blended - band, 1)),
                confidence_high_pct=min(100.0, round(blended + band, 1)),
            )
        )
        base_pct = blended

    return AnalyticsDashboardOut(
        facility_code=settings.facility_code,
        facility_name=settings.facility_name,
        total_slots=total_slots,
        occupied_slots=occupied,
        available_slots=available,
        reserved_slots=reserved,
        maintenance_slots=maintenance,
        fault_slots=fault,
        occupancy_pct=occupancy_pct,
        surge_active=surge_active,
        active_tickets_count=active_tickets_count,
        active_reservations_count=active_reservations_count,
        open_maintenance_count=open_maintenance_count,
        ev_chargers_total=ev_total,
        ev_chargers_active=ev_active,
        ev_total_power_kw=ev_power_kw,
        today_revenue=today_revenue,
        avg_dwell_minutes=avg_dwell,
        revenue_by_category=revenue_by_category,
        occupancy_by_floor=occupancy_by_floor,
        hourly_trend=hourly_trend,
        occupancy_forecast=forecast,
    )
