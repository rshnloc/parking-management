"""Deterministic synthetic seed generator for multi-floor parking facility (strictly zero PII/credentials)."""

from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import (
    AlertSeverity,
    ChargerStatus,
    FloorType,
    GateDirection,
    GateStatus,
    MaintenancePriority,
    MaintenanceStatus,
    PassTier,
    ReservationStatus,
    SlotStatus,
    SlotType,
    TelemetryEventType,
    TicketStatus,
    VehicleCategory,
    ZoneCategory,
)
from app.db.models import (
    EVCharger,
    Floor,
    Gate,
    HourlySnapshot,
    MaintenanceTicket,
    ParkingPass,
    ParkingSlot,
    ParkingTicket,
    PricingRule,
    Reservation,
    TelemetryEvent,
    Zone,
)


FLOOR_SPECS = [
    ("B2", "Basement Level 2", -2, FloorType.BASEMENT, 230, 140.0, 2, "SPIRAL_SOUTH", True),
    ("B1", "Basement Level 1", -1, FloorType.BASEMENT, 240, 160.0, 2, "SPIRAL_SOUTH", True),
    ("G", "Ground Arrival Deck", 0, FloorType.GROUND, 320, 80.0, 3, "DIRECT_PLAZA", True),
    ("L1", "Elevated Deck 1", 1, FloorType.ELEVATED, 240, 130.0, 2, "SPIRAL_NORTH", True),
    ("L2", "Elevated Deck 2", 2, FloorType.ELEVATED, 240, 90.0, 2, "SPIRAL_NORTH", True),
    ("L3", "Rooftop Solar Deck", 3, FloorType.ROOFTOP, 310, 180.0, 2, "SPIRAL_NORTH", False),
]

ZONE_SPECS: Dict[str, List[Tuple[str, str, ZoneCategory, int, int, int, int, float, SlotType]]] = {
    "B2": [
        ("A", "Long-Stay Vault A", ZoneCategory.GENERAL, 3, 6, 72, 60, 0.90, SlotType.STANDARD),
        ("B", "Deep EV Charge Bay", ZoneCategory.EV_HUB, 2, 6, 84, 65, 1.00, SlotType.EV_CHARGING),
        ("C", "Compact Reserve C", ZoneCategory.GENERAL, 3, 6, 65, 55, 0.85, SlotType.COMPACT),
    ],
    "B1": [
        ("A", "Priority Commuter A", ZoneCategory.VIP_PASS, 3, 6, 92, 80, 1.15, SlotType.STANDARD),
        ("B", "Rapid EV Corridor", ZoneCategory.EV_HUB, 2, 6, 90, 78, 1.05, SlotType.EV_CHARGING),
        ("C", "Standard Bay C", ZoneCategory.GENERAL, 3, 6, 78, 70, 1.00, SlotType.STANDARD),
    ],
    "G": [
        ("A", "Express Arrival A", ZoneCategory.EXPRESS, 3, 6, 96, 98, 1.25, SlotType.STANDARD),
        ("B", "Accessible & Oversize", ZoneCategory.ACCESSIBLE, 2, 6, 99, 95, 1.00, SlotType.ACCESSIBLE),
        ("C", "Two-Wheeler & Bay C", ZoneCategory.TWO_WHEELER, 3, 6, 88, 92, 0.80, SlotType.MOTORCYCLE),
    ],
    "L1": [
        ("A", "Central Deck A", ZoneCategory.GENERAL, 3, 6, 86, 76, 1.00, SlotType.STANDARD),
        ("B", "Deck 1 EV Wing", ZoneCategory.EV_HUB, 2, 6, 82, 74, 1.05, SlotType.EV_CHARGING),
        ("C", "Compact Deck C", ZoneCategory.GENERAL, 3, 6, 74, 68, 0.95, SlotType.COMPACT),
    ],
    "L2": [
        ("A", "Fleet & Pass Wing", ZoneCategory.VIP_PASS, 3, 6, 80, 66, 1.10, SlotType.STANDARD),
        ("B", "Large & SUV Bay", ZoneCategory.OVERSIZE, 2, 6, 76, 64, 1.15, SlotType.LARGE),
        ("C", "Upper Deck C", ZoneCategory.GENERAL, 3, 6, 70, 60, 0.95, SlotType.STANDARD),
    ],
    "L3": [
        ("A", "Solar Canopy EV", ZoneCategory.EV_HUB, 2, 6, 72, 54, 1.00, SlotType.EV_CHARGING),
        ("B", "Open-Air Oversize", ZoneCategory.OVERSIZE, 2, 6, 68, 52, 1.05, SlotType.LARGE),
        ("C", "Rooftop Economy C", ZoneCategory.GENERAL, 3, 6, 62, 48, 0.85, SlotType.STANDARD),
    ],
}


def seed_database_if_empty(db: Session) -> bool:
    """Populate initial multi-floor topology and synthetic operational history if DB is empty."""
    existing_floor = db.scalar(select(Floor.id).limit(1))
    if existing_floor is not None:
        return False

    rng = random.Random(42026)
    now = datetime.now(timezone.utc)

    # 1. Pricing Rules
    pricing_rows = [
        ("RATE-MOTO", "Two-Wheeler Standard", VehicleCategory.MOTORCYCLE, 2.0, 14.0, 15, 1.15, 1.20, 1.05, 0.34),
        ("RATE-COMP", "Compact Vehicle", VehicleCategory.COMPACT, 3.5, 28.0, 15, 1.20, 1.30, 1.10, 0.34),
        ("RATE-SEDAN", "Standard Sedan", VehicleCategory.SEDAN, 4.5, 36.0, 15, 1.25, 1.35, 1.10, 0.34),
        ("RATE-SUV", "SUV / Crossover", VehicleCategory.SUV, 5.5, 42.0, 15, 1.25, 1.35, 1.15, 0.34),
        ("RATE-VAN", "Oversize / Utility Van", VehicleCategory.VAN, 6.5, 48.0, 10, 1.30, 1.40, 1.15, 0.34),
        ("RATE-EV", "Electric Vehicle", VehicleCategory.EV, 4.5, 36.0, 15, 1.20, 1.30, 1.10, 0.34),
        ("RATE-ACC", "Accessible Priority", VehicleCategory.ACCESSIBLE, 3.0, 22.0, 30, 1.00, 1.00, 1.00, 0.28),
    ]
    for code, name, vcat, hourly, dmax, grace, peak, surge, wknd, ev_rate in pricing_rows:
        db.add(
            PricingRule(
                rule_code=code,
                name=name,
                vehicle_category=vcat,
                hourly_rate=hourly,
                daily_max=dmax,
                grace_minutes=grace,
                peak_multiplier=peak,
                surge_multiplier=surge,
                weekend_multiplier=wknd,
                ev_kwh_rate=ev_rate,
                is_active=True,
                updated_at=now,
            )
        )

    # 2. Floors, Zones, Slots, EV Chargers
    floors_by_code: Dict[str, Floor] = {}
    all_slots: List[ParkingSlot] = []
    ev_slots: List[ParkingSlot] = []

    for code, name, order, ftype, clearance, ev_budget, elev_cnt, ramp, is_cov in FLOOR_SPECS:
        floor = Floor(
            code=code,
            name=name,
            level_order=order,
            floor_type=ftype,
            height_clearance_cm=clearance,
            ev_power_budget_kw=ev_budget,
            lighting_mode="AUTO_ECO" if code != "G" else "FULL",
            ventilation_level="NORMAL",
            elevator_count=elev_cnt,
            ramp_access=ramp,
            is_active=True,
        )
        db.add(floor)
        db.flush()
        floors_by_code[code] = floor

        for zcode, zname, zcat, rows, cols, elev_score, exit_score, mult, default_slot_type in ZONE_SPECS[code]:
            zone = Zone(
                floor_id=floor.id,
                code=zcode,
                name=zname,
                category=zcat,
                grid_rows=rows,
                grid_cols=cols,
                elevator_proximity_score=elev_score,
                exit_proximity_score=exit_score,
                base_hourly_multiplier=mult,
            )
            db.add(zone)
            db.flush()

            slot_counter = 1
            for r in range(rows):
                for c in range(cols):
                    slot_type = default_slot_type
                    if code == "G" and zcode == "B" and r == 1:
                        slot_type = SlotType.LARGE
                    elif code == "G" and zcode == "C" and r == 2:
                        slot_type = SlotType.STANDARD
                    elif code == "L1" and zcode == "A" and r == 0 and c < 2:
                        slot_type = SlotType.ACCESSIBLE

                    has_ev = slot_type == SlotType.EV_CHARGING
                    slot_code = f"{code}-{zcode}{slot_counter:02d}"
                    slot_counter += 1

                    dist_elev = round(8.0 + (100 - elev_score) * 0.45 + r * 3.5 + c * 2.1, 1)
                    dist_exit = round(10.0 + (100 - exit_score) * 0.55 + r * 4.0 + c * 2.5, 1)

                    slot = ParkingSlot(
                        floor_id=floor.id,
                        zone_id=zone.id,
                        slot_code=slot_code,
                        row_idx=r,
                        col_idx=c,
                        slot_type=slot_type,
                        status=SlotStatus.AVAILABLE,
                        sensor_health=round(rng.uniform(96.5, 100.0), 1),
                        sensor_online=True,
                        has_ev_charger=has_ev,
                        is_covered=is_cov,
                        distance_to_elevator_m=dist_elev,
                        distance_to_exit_m=dist_exit,
                    )
                    db.add(slot)
                    db.flush()
                    all_slots.append(slot)

                    if has_ev:
                        max_kw = 50.0 if code in ("B1", "L3") and c % 3 == 0 else 22.0
                        connector = "CCS2" if max_kw >= 50.0 else ("NACS" if c % 2 == 0 else "TYPE2")
                        charger = EVCharger(
                            slot_id=slot.id,
                            charger_code=f"EV-{slot_code}",
                            connector_type=connector,
                            max_power_kw=max_kw,
                            allocated_power_kw=0.0,
                            status=ChargerStatus.IDLE,
                            energy_delivered_kwh=round(rng.uniform(420.0, 1850.0), 1),
                            session_kwh=0.0,
                            current_soc_pct=rng.randint(35, 70),
                            target_soc_pct=90,
                            temperature_c=round(rng.uniform(26.0, 32.0), 1),
                        )
                        db.add(charger)
                        ev_slots.append(slot)

    db.flush()

    # 3. Gates
    ground_id = floors_by_code["G"].id
    b1_id = floors_by_code["B1"].id
    gates_spec = [
        ("GATE-IN-N", "North Plaza Entry", GateDirection.ENTRY, ground_id, 1482),
        ("GATE-IN-S", "South Tunnel Entry", GateDirection.ENTRY, b1_id, 940),
        ("GATE-OUT-E", "East Boulevard Exit", GateDirection.EXIT, ground_id, 1421),
        ("GATE-OUT-W", "West Express Exit", GateDirection.EXIT, b1_id, 895),
    ]
    gates: List[Gate] = []
    for gcode, gname, gdir, fid, cycles in gates_spec:
        gate = Gate(
            gate_code=gcode,
            name=gname,
            direction=gdir,
            floor_id=fid,
            status=GateStatus.OPERATIONAL,
            lpr_camera_online=True,
            barrier_cycles=cycles,
            last_triggered_at=now - timedelta(minutes=rng.randint(2, 18)),
        )
        db.add(gate)
        gates.append(gate)
    db.flush()

    entry_gates = [g for g in gates if g.direction == GateDirection.ENTRY]
    exit_gates = [g for g in gates if g.direction == GateDirection.EXIT]

    # 4. Anonymous Facility Passes (Zero PII)
    pass_specs = [
        ("PASS-1001", PassTier.COMMUTER, "TAG-P101", VehicleCategory.SEDAN, 20.0, "B1"),
        ("PASS-1002", PassTier.EV_PRIORITY, "TAG-P102", VehicleCategory.EV, 25.0, "B1"),
        ("PASS-1003", PassTier.FLEET, "TAG-P103", VehicleCategory.VAN, 30.0, "L2"),
        ("PASS-1004", PassTier.ALL_ACCESS, "TAG-P104", VehicleCategory.SUV, 35.0, "G"),
        ("PASS-1005", PassTier.COMMUTER, "TAG-P105", VehicleCategory.COMPACT, 20.0, "L1"),
        ("PASS-1006", PassTier.EV_PRIORITY, "TAG-P106", VehicleCategory.EV, 25.0, "B2"),
        ("PASS-1007", PassTier.FLEET, "TAG-P107", VehicleCategory.SEDAN, 30.0, "L2"),
        ("PASS-1008", PassTier.COMMUTER, "TAG-P108", VehicleCategory.MOTORCYCLE, 25.0, "G"),
    ]
    passes: List[ParkingPass] = []
    for pcode, tier, vtag, vcat, disc, fcode in pass_specs:
        p = ParkingPass(
            pass_code=pcode,
            tier=tier,
            vehicle_tag=vtag,
            vehicle_category=vcat,
            discount_pct=disc,
            preferred_floor_id=floors_by_code[fcode].id,
            is_active=True,
            valid_from=now - timedelta(days=30),
            valid_until=now + timedelta(days=335),
            monthly_entries=rng.randint(8, 26),
        )
        db.add(p)
        passes.append(p)
    db.flush()

    # 5. Maintenance Locks (lock 4 specific slots cleanly before placing active sessions)
    maint_candidates = [all_slots[14], all_slots[68], all_slots[132], all_slots[210]]
    maint_specs = [
        ("WO-2041", "SENSOR", maint_candidates[0], MaintenancePriority.MEDIUM, MaintenanceStatus.OPEN,
         "Ultrasonic bay sensor intermittent echo drift", SlotStatus.FAULT, False, 48.0),
        ("WO-2042", "SLOT", maint_candidates[1], MaintenancePriority.HIGH, MaintenanceStatus.IN_PROGRESS,
         "Bay safety bollard repainting and floor sealant cure", SlotStatus.MAINTENANCE, True, 98.0),
        ("WO-2043", "CHARGER", maint_candidates[2], MaintenancePriority.HIGH, MaintenanceStatus.OPEN,
         "EV cable latch microswitch inspection scheduled", SlotStatus.MAINTENANCE, True, 92.0),
        ("WO-2044", "GATE", None, MaintenancePriority.LOW, MaintenanceStatus.RESOLVED,
         "Routine optical barrier calibration completed", None, True, 99.5),
    ]
    locked_slot_ids = set()
    for wocode, ttype, slot_obj, prio, mstatus, summary, sstatus, sonline, shealth in maint_specs:
        fid = slot_obj.floor_id if slot_obj else ground_id
        if slot_obj and mstatus != MaintenanceStatus.RESOLVED:
            slot_obj.status = sstatus
            slot_obj.sensor_online = sonline
            slot_obj.sensor_health = shealth
            locked_slot_ids.add(slot_obj.id)
            if slot_obj.charger:
                slot_obj.charger.status = ChargerStatus.OFFLINE
        db.add(
            MaintenanceTicket(
                work_order_code=wocode,
                target_type=ttype,
                floor_id=fid,
                slot_id=slot_obj.id if slot_obj else None,
                gate_id=gates[0].id if ttype == "GATE" else None,
                priority=prio,
                status=mstatus,
                summary=summary,
                resolution_notes="Verified nominal cycle test." if mstatus == MaintenanceStatus.RESOLVED else None,
                created_at=now - timedelta(hours=rng.randint(2, 36)),
                resolved_at=(now - timedelta(hours=1)) if mstatus == MaintenanceStatus.RESOLVED else None,
            )
        )

    # 6. Reservations (reserve 8 slots)
    available_pool = [s for s in all_slots if s.id not in locked_slot_ids]
    rng.shuffle(available_pool)
    reserved_slots = available_pool[:8]
    reserved_slot_ids = {s.id for s in reserved_slots}

    for idx, slot in enumerate(reserved_slots, start=1):
        slot.status = SlotStatus.RESERVED
        vcat = (
            VehicleCategory.EV
            if slot.has_ev_charger
            else (VehicleCategory.ACCESSIBLE if slot.slot_type == SlotType.ACCESSIBLE else VehicleCategory.SEDAN)
        )
        db.add(
            Reservation(
                reservation_code=f"RES-2026-{100 + idx}",
                vehicle_tag=f"TAG-R{200 + idx}",
                vehicle_category=vcat,
                slot_id=slot.id,
                floor_id=slot.floor_id,
                status=ReservationStatus.CONFIRMED,
                requires_ev=slot.has_ev_charger,
                requires_accessible=slot.slot_type == SlotType.ACCESSIBLE,
                start_time=now - timedelta(minutes=10) if idx <= 3 else now + timedelta(minutes=25 * idx),
                end_time=now + timedelta(hours=4 + (idx % 4)),
                created_at=now - timedelta(hours=3),
                notes="Pre-booked slot hold",
            )
        )

    # 7. Active Parking Tickets (~125 active vehicles across all 6 floors)
    occupy_candidates = [s for s in all_slots if s.id not in locked_slot_ids and s.id not in reserved_slot_ids]
    rng.shuffle(occupy_candidates)
    active_slots = occupy_candidates[:124]

    slot_to_vehicle = {
        SlotType.MOTORCYCLE: VehicleCategory.MOTORCYCLE,
        SlotType.COMPACT: VehicleCategory.COMPACT,
        SlotType.STANDARD: VehicleCategory.SEDAN,
        SlotType.LARGE: VehicleCategory.SUV,
        SlotType.EV_CHARGING: VehicleCategory.EV,
        SlotType.ACCESSIBLE: VehicleCategory.ACCESSIBLE,
    }

    ticket_seq = 1
    for idx, slot in enumerate(active_slots):
        slot.status = SlotStatus.OCCUPIED
        entry_mins_ago = rng.randint(12, 320)
        entry_dt = now - timedelta(minutes=entry_mins_ago)
        slot.last_occupied_at = entry_dt

        vcat = slot_to_vehicle[slot.slot_type]
        if slot.slot_type == SlotType.STANDARD and idx % 5 == 0:
            vcat = VehicleCategory.SUV
        elif slot.slot_type == SlotType.LARGE and idx % 3 == 0:
            vcat = VehicleCategory.VAN

        linked_pass = passes[idx] if idx < len(passes) and idx % 2 == 0 else None
        vtag = linked_pass.vehicle_tag if linked_pass else f"TAG-{1000 + ticket_seq}"

        ev_kwh = 0.0
        if slot.has_ev_charger and slot.charger:
            charger = slot.charger
            charger.status = ChargerStatus.CHARGING
            power_draw = round(min(charger.max_power_kw, rng.choice([11.0, 18.5, 22.0, 42.0])), 1)
            charger.allocated_power_kw = power_draw
            ev_kwh = round((entry_mins_ago / 60.0) * power_draw * 0.65, 2)
            charger.session_kwh = ev_kwh
            charger.energy_delivered_kwh = round(charger.energy_delivered_kwh + ev_kwh, 2)
            charger.current_soc_pct = min(96, rng.randint(48, 88))
            charger.temperature_c = round(rng.uniform(34.0, 41.5), 1)
            tcode = f"TKT-{now.strftime('%Y%m%d')}-{ticket_seq:04d}"
            charger.active_ticket_code = tcode
        else:
            tcode = f"TKT-{now.strftime('%Y%m%d')}-{ticket_seq:04d}"

        db.add(
            ParkingTicket(
                ticket_code=tcode,
                vehicle_tag=vtag,
                vehicle_category=vcat,
                slot_id=slot.id,
                entry_gate_id=entry_gates[idx % len(entry_gates)].id,
                pass_id=linked_pass.id if linked_pass else None,
                status=TicketStatus.ACTIVE,
                entry_time=entry_dt,
                ev_kwh_consumed=ev_kwh,
                is_simulated=False,
            )
        )
        ticket_seq += 1

    # 8. Completed Historical Tickets (last 24h) for analytics & receipts
    completed_pool = occupy_candidates[124:174]
    payment_methods = ["CARD_TERMINAL", "KIOSK_TAP", "MOBILE_PAY", "AUTOMATED_PASS"]
    for idx, slot in enumerate(completed_pool):
        dur_mins = rng.randint(25, 280)
        exit_mins_ago = rng.randint(15, 1300)
        exit_dt = now - timedelta(minutes=exit_mins_ago)
        entry_dt = exit_dt - timedelta(minutes=dur_mins)
        vcat = slot_to_vehicle[slot.slot_type]
        hours_billed = max(1.0, dur_mins / 60.0)
        base_fee = round(hours_billed * rng.uniform(3.5, 6.0), 2)
        surge_fee = round(base_fee * 0.25, 2) if idx % 3 == 0 else 0.0
        ev_kwh = round(rng.uniform(6.0, 28.0), 2) if vcat == VehicleCategory.EV else 0.0
        ev_fee = round(ev_kwh * 0.34, 2)
        discount = round(base_fee * 0.20, 2) if idx % 6 == 0 else 0.0
        total = round(max(0.0, base_fee + surge_fee + ev_fee - discount), 2)

        tcode = f"TKT-HIST-{ticket_seq:04d}"
        ticket_seq += 1
        db.add(
            ParkingTicket(
                ticket_code=tcode,
                vehicle_tag=f"TAG-H{300 + idx}",
                vehicle_category=vcat,
                slot_id=slot.id,
                entry_gate_id=entry_gates[idx % len(entry_gates)].id,
                exit_gate_id=exit_gates[idx % len(exit_gates)].id,
                status=TicketStatus.COMPLETED,
                entry_time=entry_dt,
                exit_time=exit_dt,
                duration_minutes=dur_mins,
                base_fee=base_fee,
                surge_fee=surge_fee,
                ev_energy_fee=ev_fee,
                discount_amount=discount,
                total_fee=total,
                ev_kwh_consumed=ev_kwh,
                payment_method=payment_methods[idx % len(payment_methods)],
                is_simulated=False,
            )
        )

    # 9. 24-Hour Snapshots per Floor for Analytics Curves
    base_hour = now.replace(minute=0, second=0, microsecond=0)
    floor_list = list(floors_by_code.values())
    for h_offset in range(23, -1, -1):
        snap_dt = base_hour - timedelta(hours=h_offset)
        hod = snap_dt.hour
        # Diurnal demand profile: low overnight, morning ramp, midday plateau, evening taper
        if 0 <= hod < 6:
            load_factor = 0.18 + (hod * 0.02)
        elif 6 <= hod < 10:
            load_factor = 0.32 + ((hod - 6) * 0.14)
        elif 10 <= hod < 17:
            load_factor = 0.72 + ((hod % 3) * 0.05)
        elif 17 <= hod < 21:
            load_factor = 0.68 - ((hod - 17) * 0.10)
        else:
            load_factor = 0.28

        for floor in floor_list:
            floor_cap = sum(z.grid_rows * z.grid_cols for z in floor.zones)
            # Ground & B1 fill slightly faster
            bias = 1.12 if floor.code in ("G", "B1") else (0.88 if floor.code == "L3" else 1.0)
            occ = min(floor_cap - 2, max(2, int(floor_cap * load_factor * bias + rng.randint(-2, 2))))
            res = min(3, max(0, floor_cap - occ - 1))
            avail = max(0, floor_cap - occ - res)
            ev_cnt = min(occ, max(0, int(occ * 0.15)))
            entries = max(1, int(occ * 0.22 + rng.randint(0, 4)))
            exits = max(1, int(occ * 0.19 + rng.randint(0, 4)))
            rev = round(occ * rng.uniform(2.8, 4.4), 2)
            db.add(
                HourlySnapshot(
                    snapshot_hour=snap_dt,
                    floor_id=floor.id,
                    occupied_count=occ,
                    available_count=avail,
                    reserved_count=res,
                    ev_charging_count=ev_cnt,
                    revenue_amount=rev,
                    entries_count=entries,
                    exits_count=exits,
                )
            )

    # 10. Initial Telemetry Events
    initial_events = [
        (TelemetryEventType.VEHICLE_ENTERED, AlertSeverity.INFO, floors_by_code["G"].id, None, gates[0].id,
         "TKT-2026-INIT1", "Express arrival cleared at North Plaza Entry -> G-A02"),
        (TelemetryEventType.EV_CHARGE_STARTED, AlertSeverity.INFO, floors_by_code["B1"].id, None, None,
         None, "EV Rapid Corridor load balancer active across 6 bays"),
        (TelemetryEventType.SENSOR_FAULT, AlertSeverity.WARNING, floors_by_code["B2"].id, maint_candidates[0].id, None,
         None, "Ultrasonic sensor drift detected on slot B2-C03; work order WO-2041 opened"),
        (TelemetryEventType.RESERVATION_CREATED, AlertSeverity.INFO, floors_by_code["L1"].id, None, None,
         None, "Advance reservation hold verified for Deck 1"),
    ]
    for idx, (etype, sev, fid, sid, gid, tcode, msg) in enumerate(initial_events):
        db.add(
            TelemetryEvent(
                event_type=etype,
                severity=sev,
                floor_id=fid,
                slot_id=sid,
                gate_id=gid,
                ticket_code=tcode,
                message=msg,
                created_at=now - timedelta(minutes=25 - idx * 5),
            )
        )

    db.commit()
    return True
