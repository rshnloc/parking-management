"""Reservations, EV chargers, dynamic pricing, maintenance, analytics, telemetry, and simulator routes."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import AlertSeverity, MaintenanceStatus, ReservationStatus, VehicleCategory
from app.core.exceptions import EntityNotFoundError
from app.db.models import PricingRule
from app.db.session import get_db
from app.schemas.operations import (
    AnalyticsDashboardOut,
    EVChargeActionRequest,
    EVChargerOut,
    EVFloorLoadOut,
    FeeEstimateRequest,
    MaintenanceCreate,
    MaintenanceOut,
    MaintenanceResolveRequest,
    PricingRuleOut,
    PricingRuleUpdate,
    ReservationCreate,
    ReservationOut,
    SimulationConfigRequest,
    SimulationStatusOut,
    TelemetryEventOut,
)
from app.schemas.parking import CheckInResponse, FeeBreakdown
from app.services import (
    analytics_service,
    ev_service,
    maintenance_service,
    pricing_engine,
    reservation_service,
    telemetry_service,
)
from app.services.simulation_service import simulator

router = APIRouter(prefix="/api", tags=["Operations"])


# --- Reservations ---
@router.get("/reservations", response_model=List[ReservationOut])
def list_reservations(
    status: Optional[ReservationStatus] = Query(default=None),
    db: Session = Depends(get_db),
):
    return reservation_service.list_reservations(db, status=status)


@router.post("/reservations", response_model=ReservationOut, status_code=201)
def create_reservation(payload: ReservationCreate, db: Session = Depends(get_db)):
    return reservation_service.create_reservation(db, payload)


@router.post("/reservations/{reservation_code}/cancel", response_model=ReservationOut)
def cancel_reservation(reservation_code: str, db: Session = Depends(get_db)):
    return reservation_service.cancel_reservation(db, reservation_code)


@router.post("/reservations/{reservation_code}/check-in", response_model=CheckInResponse)
def check_in_reservation(
    reservation_code: str,
    entry_gate_code: str = Query(default="GATE-IN-N"),
    db: Session = Depends(get_db),
):
    return reservation_service.check_in_reservation(db, reservation_code, entry_gate_code)


@router.post("/reservations/expire-stale")
def expire_reservations(db: Session = Depends(get_db)):
    expired = reservation_service.expire_stale_reservations(db)
    return {"expired_count": expired}


# --- EV Charging ---
@router.get("/ev/chargers", response_model=List[EVChargerOut])
def list_chargers(
    floor_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
):
    return ev_service.list_ev_chargers(db, floor_id=floor_id)


@router.get("/ev/loads", response_model=List[EVFloorLoadOut])
def get_ev_loads(db: Session = Depends(get_db)):
    return ev_service.get_floor_ev_loads(db)


@router.post("/ev/chargers/{charger_id}/start", response_model=EVChargerOut)
def start_ev_charger(
    charger_id: int, payload: EVChargeActionRequest, db: Session = Depends(get_db)
):
    return ev_service.start_charger(db, charger_id, payload)


@router.post("/ev/chargers/{charger_id}/stop", response_model=EVChargerOut)
def stop_ev_charger(charger_id: int, db: Session = Depends(get_db)):
    return ev_service.stop_charger(db, charger_id)


# --- Pricing ---
@router.get("/pricing/rules", response_model=List[PricingRuleOut])
def list_pricing_rules(db: Session = Depends(get_db)):
    return list(db.scalars(select(PricingRule).order_by(PricingRule.id)).all())


@router.patch("/pricing/rules/{vehicle_category}", response_model=PricingRuleOut)
def update_pricing_rule(
    vehicle_category: VehicleCategory,
    payload: PricingRuleUpdate,
    db: Session = Depends(get_db),
):
    rule = db.scalar(
        select(PricingRule).where(PricingRule.vehicle_category == vehicle_category)
    )
    if rule is None:
        raise EntityNotFoundError(f"Pricing rule for {vehicle_category.value} not found")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(rule, field, value)
    rule.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(rule)
    return rule


@router.post("/pricing/estimate", response_model=FeeBreakdown)
def estimate_parking_fee(payload: FeeEstimateRequest, db: Session = Depends(get_db)):
    return pricing_engine.estimate_fee(db, payload)


# --- Maintenance ---
@router.get("/maintenance", response_model=List[MaintenanceOut])
def list_maintenance(
    status: Optional[MaintenanceStatus] = Query(default=None),
    db: Session = Depends(get_db),
):
    return maintenance_service.list_maintenance_tickets(db, status=status)


@router.post("/maintenance", response_model=MaintenanceOut, status_code=201)
def create_maintenance(payload: MaintenanceCreate, db: Session = Depends(get_db)):
    return maintenance_service.create_maintenance_ticket(db, payload)


@router.patch("/maintenance/{work_order_code}", response_model=MaintenanceOut)
def update_maintenance(
    work_order_code: str,
    payload: MaintenanceResolveRequest,
    db: Session = Depends(get_db),
):
    return maintenance_service.update_maintenance_ticket(db, work_order_code, payload)


# --- Analytics & Telemetry ---
@router.get("/analytics/dashboard", response_model=AnalyticsDashboardOut)
def get_dashboard(db: Session = Depends(get_db)):
    return analytics_service.get_analytics_dashboard(db)


@router.get("/telemetry/events", response_model=List[TelemetryEventOut])
def get_telemetry(
    limit: int = Query(default=50, ge=1, le=200),
    severity: Optional[AlertSeverity] = Query(default=None),
    floor_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
):
    return telemetry_service.list_telemetry_events(
        db, limit=limit, severity=severity, floor_id=floor_id
    )


# --- Live Traffic Simulator ---
@router.get("/simulation/status", response_model=SimulationStatusOut)
def simulation_status():
    return simulator.status()


@router.post("/simulation/start", response_model=SimulationStatusOut)
async def start_simulation():
    return await simulator.start()


@router.post("/simulation/stop", response_model=SimulationStatusOut)
async def stop_simulation():
    return await simulator.stop()


@router.post("/simulation/tick")
def trigger_simulation_tick(db: Session = Depends(get_db)):
    summary = simulator.run_single_tick(db)
    return {"status": simulator.status(), "tick": summary}


@router.patch("/simulation/config", response_model=SimulationStatusOut)
def configure_simulation(payload: SimulationConfigRequest):
    if payload.tick_interval_seconds is not None:
        simulator.tick_interval_seconds = payload.tick_interval_seconds
    return simulator.status()
