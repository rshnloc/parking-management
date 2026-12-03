"""Live multi-floor traffic and EV charging simulator."""

from __future__ import annotations

import asyncio
import random
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.enums import ChargerStatus, TicketStatus, VehicleCategory
from app.core.events import event_hub
from app.db.models import EVCharger, ParkingTicket
from app.db.session import SessionLocal
from app.schemas.operations import SimulationStatusOut
from app.schemas.parking import VehicleCheckInRequest, VehicleCheckoutRequest
from app.services.parking_service import check_in_vehicle, checkout_vehicle


class TrafficSimulator:
    """Async background traffic generator for realistic live garage activity."""

    def __init__(self) -> None:
        self.running: bool = False
        self.tick_interval_seconds: float = settings.simulation_tick_seconds
        self.ticks_executed: int = 0
        self.simulated_entries: int = 0
        self.simulated_exits: int = 0
        self.last_tick_at: Optional[datetime] = None
        self._task: Optional[asyncio.Task] = None
        self._rng = random.Random()

    def status(self) -> SimulationStatusOut:
        return SimulationStatusOut(
            running=self.running,
            tick_interval_seconds=self.tick_interval_seconds,
            ticks_executed=self.ticks_executed,
            simulated_entries=self.simulated_entries,
            simulated_exits=self.simulated_exits,
            last_tick_at=self.last_tick_at,
        )

    async def start(self) -> SimulationStatusOut:
        if self.running:
            return self.status()
        self.running = True
        self._task = asyncio.create_task(self._loop())
        await event_hub.broadcast("SIMULATION_STATUS", self.status().model_dump(mode="json"))
        return self.status()

    async def stop(self) -> SimulationStatusOut:
        self.running = False
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        await event_hub.broadcast("SIMULATION_STATUS", self.status().model_dump(mode="json"))
        return self.status()

    def run_single_tick(self, db: Session) -> dict:
        """Execute one deterministic traffic & EV telemetry tick synchronously."""
        actions: list[str] = []
        now = datetime.now(timezone.utc)

        # 1. Advance active EV chargers
        charging = db.scalars(
            select(EVCharger).where(EVCharger.status.in_([ChargerStatus.CHARGING, ChargerStatus.THROTTLED]))
        ).all()
        for ch in charging:
            delta_kwh = round((ch.allocated_power_kw * (self.tick_interval_seconds / 3600.0)) * 12.0, 2)
            ch.session_kwh = round(ch.session_kwh + delta_kwh, 2)
            ch.energy_delivered_kwh = round(ch.energy_delivered_kwh + delta_kwh, 2)
            ch.current_soc_pct = min(ch.target_soc_pct, ch.current_soc_pct + (1 if self._rng.random() < 0.35 else 0))
            if ch.active_ticket_code:
                tkt = db.scalar(select(ParkingTicket).where(ParkingTicket.ticket_code == ch.active_ticket_code))
                if tkt:
                    tkt.ev_kwh_consumed = ch.session_kwh
        db.commit()

        # 2. Decide whether to admit a simulated vehicle
        active_tickets = db.scalars(
            select(ParkingTicket).where(ParkingTicket.status == TicketStatus.ACTIVE)
        ).all()

        if len(active_tickets) < 220 and self._rng.random() < 0.72:
            vcat = self._rng.choices(
                [
                    VehicleCategory.SEDAN,
                    VehicleCategory.COMPACT,
                    VehicleCategory.SUV,
                    VehicleCategory.EV,
                    VehicleCategory.MOTORCYCLE,
                    VehicleCategory.VAN,
                    VehicleCategory.ACCESSIBLE,
                ],
                weights=[32, 22, 18, 15, 7, 4, 2],
            )[0]
            gate_code = self._rng.choice(["GATE-IN-N", "GATE-IN-S"])
            tag = f"SIM-{self._rng.randint(1000, 9999)}"
            try:
                res = check_in_vehicle(
                    db,
                    VehicleCheckInRequest(
                        vehicle_tag=tag,
                        vehicle_category=vcat,
                        entry_gate_code=gate_code,
                        needs_ev_charger=(vcat == VehicleCategory.EV and self._rng.random() < 0.75),
                        start_ev_charging=(vcat == VehicleCategory.EV),
                        prefer_near_elevator=self._rng.random() < 0.65,
                    ),
                    is_simulated=True,
                )
                self.simulated_entries += 1
                actions.append(f"IN:{res.ticket.vehicle_tag}->{res.recommendation.slot_code}")
            except Exception:
                db.rollback()

        # 3. Decide whether to exit an existing ticket (prefer older simulated or older active tickets)
        if len(active_tickets) > 65 and self._rng.random() < 0.58:
            candidate = self._rng.choice(active_tickets)
            gate_code = self._rng.choice(["GATE-OUT-E", "GATE-OUT-W"])
            method = self._rng.choice(["CARD_TERMINAL", "KIOSK_TAP", "MOBILE_PAY"])
            try:
                out = checkout_vehicle(
                    db,
                    candidate.ticket_code,
                    VehicleCheckoutRequest(exit_gate_code=gate_code, payment_method=method),
                )
                self.simulated_exits += 1
                actions.append(f"OUT:{out.ticket.vehicle_tag}:${out.breakdown.total_fee:.2f}")
            except Exception:
                db.rollback()

        self.ticks_executed += 1
        self.last_tick_at = now
        return {"ticks": self.ticks_executed, "actions": actions}

    async def _loop(self) -> None:
        while self.running:
            try:
                with SessionLocal() as db:
                    summary = self.run_single_tick(db)
                await event_hub.broadcast(
                    "SIMULATION_TICK",
                    {**self.status().model_dump(mode="json"), "actions": summary["actions"]},
                )
            except Exception:
                pass
            await asyncio.sleep(self.tick_interval_seconds)


simulator = TrafficSimulator()
