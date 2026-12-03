"""FastAPI entrypoint for StrataPark Multi-Floor Parking Management System."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.facility import router as facility_router
from app.api.operations import router as operations_router
from app.api.parking import router as parking_router
from app.api.ws import router as ws_router
from app.core.config import settings
from app.core.exceptions import ParkingDomainError
from app.db.base import Base
from app.db.seed import seed_database_if_empty
from app.db.session import SessionLocal, engine
from app.services.simulation_service import simulator


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    if settings.auto_seed_on_startup:
        with SessionLocal() as db:
            seed_database_if_empty(db)
    yield
    if simulator.running:
        await simulator.stop()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Multi-floor smart parking allocation, dynamic pricing, EV load balancing, and telemetry API.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(ParkingDomainError)
async def domain_error_handler(_request: Request, exc: ParkingDomainError):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error_code": exc.error_code,
            "message": exc.message,
            "detail": exc.detail,
        },
    )


@app.get("/health", tags=["System"])
def health_check():
    return {
        "status": "ok",
        "facility_code": settings.facility_code,
        "version": settings.app_version,
    }


app.include_router(facility_router)
app.include_router(parking_router)
app.include_router(operations_router)
app.include_router(ws_router)
