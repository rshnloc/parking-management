"""Parking check-in, slot allocation preview, checkout, relocation, and passes routes."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.enums import TicketStatus
from app.db.session import get_db
from app.schemas.parking import (
    AllocationCriteria,
    CheckInResponse,
    CheckoutQuoteOut,
    ParkingPassCreate,
    ParkingPassOut,
    RelocateSlotRequest,
    SlotRecommendation,
    TicketOut,
    VehicleCheckInRequest,
    VehicleCheckoutRequest,
)
from app.services import parking_service

router = APIRouter(prefix="/api", tags=["Parking Operations"])


@router.post("/parking/recommend", response_model=List[SlotRecommendation])
def recommend_slots(
    criteria: AllocationCriteria,
    limit: int = Query(default=5, ge=1, le=20),
    db: Session = Depends(get_db),
):
    return parking_service.recommend_slots(db, criteria, limit=limit)


@router.post("/parking/check-in", response_model=CheckInResponse, status_code=201)
def check_in(payload: VehicleCheckInRequest, db: Session = Depends(get_db)):
    return parking_service.check_in_vehicle(db, payload)


@router.get("/parking/tickets", response_model=List[TicketOut])
def list_tickets(
    status: Optional[TicketStatus] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=300),
    db: Session = Depends(get_db),
):
    return parking_service.list_tickets(db, status=status, search=search, limit=limit)


@router.get("/parking/tickets/{ticket_code}/quote", response_model=CheckoutQuoteOut)
def checkout_quote(
    ticket_code: str,
    lost_ticket: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    return parking_service.get_checkout_quote(db, ticket_code, lost_ticket=lost_ticket)


@router.post("/parking/tickets/{ticket_code}/checkout", response_model=CheckoutQuoteOut)
def checkout(
    ticket_code: str, payload: VehicleCheckoutRequest, db: Session = Depends(get_db)
):
    return parking_service.checkout_vehicle(db, ticket_code, payload)


@router.post("/parking/tickets/{ticket_code}/relocate", response_model=TicketOut)
def relocate(
    ticket_code: str, payload: RelocateSlotRequest, db: Session = Depends(get_db)
):
    return parking_service.relocate_ticket_slot(db, ticket_code, payload)


@router.get("/passes", response_model=List[ParkingPassOut])
def list_passes(db: Session = Depends(get_db)):
    return parking_service.list_passes(db)


@router.post("/passes", response_model=ParkingPassOut, status_code=201)
def create_pass(payload: ParkingPassCreate, db: Session = Depends(get_db)):
    return parking_service.create_pass(db, payload)


@router.post("/passes/{pass_id}/toggle", response_model=ParkingPassOut)
def toggle_pass(pass_id: int, db: Session = Depends(get_db)):
    return parking_service.toggle_pass_status(db, pass_id)
