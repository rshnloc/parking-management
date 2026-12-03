"""Facility infrastructure API routes (floors, zones, slots, and gates)."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.enums import SlotStatus
from app.db.session import get_db
from app.schemas.facility import (
    FloorDetailOut,
    FloorEnvironmentUpdate,
    FloorSummaryOut,
    GateActionRequest,
    GateOut,
    SlotOut,
    SlotStatusUpdate,
)
from app.services import facility_service

router = APIRouter(prefix="/api", tags=["Facility"])


@router.get("/floors", response_model=List[FloorSummaryOut])
def get_floors(db: Session = Depends(get_db)):
    return facility_service.list_floors_summary(db)


@router.get("/floors/{floor_id}", response_model=FloorDetailOut)
def get_floor_detail(floor_id: int, db: Session = Depends(get_db)):
    return facility_service.get_floor_detail(db, floor_id)


@router.patch("/floors/{floor_id}/environment", response_model=FloorSummaryOut)
def patch_floor_environment(
    floor_id: int, payload: FloorEnvironmentUpdate, db: Session = Depends(get_db)
):
    return facility_service.update_floor_environment(db, floor_id, payload)


@router.get("/slots", response_model=List[SlotOut])
def get_slots(
    floor_id: Optional[int] = Query(default=None),
    status: Optional[SlotStatus] = Query(default=None),
    ev_only: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    return facility_service.list_slots(db, floor_id=floor_id, status=status, ev_only=ev_only)


@router.patch("/slots/{slot_id}/status", response_model=SlotOut)
def patch_slot_status(
    slot_id: int, payload: SlotStatusUpdate, db: Session = Depends(get_db)
):
    return facility_service.update_slot_status(db, slot_id, payload)


@router.get("/gates", response_model=List[GateOut])
def get_gates(db: Session = Depends(get_db)):
    return facility_service.list_gates(db)


@router.post("/gates/{gate_id}/action", response_model=GateOut)
def trigger_gate_action(
    gate_id: int, payload: GateActionRequest, db: Session = Depends(get_db)
):
    return facility_service.execute_gate_action(db, gate_id, payload)
