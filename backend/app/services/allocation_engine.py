"""Multi-floor slot allocation engine with weighted scoring and compatibility matrix."""

from __future__ import annotations

from typing import Dict, List, Set, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.enums import SlotStatus, SlotType, VehicleCategory
from app.core.exceptions import SlotUnavailableError
from app.db.models import Floor, ParkingSlot, Zone
from app.schemas.parking import AllocationCriteria, SlotRecommendation


# Ordered from most preferred to acceptable fallback for each vehicle category
VEHICLE_SLOT_COMPATIBILITY: Dict[VehicleCategory, List[SlotType]] = {
    VehicleCategory.MOTORCYCLE: [SlotType.MOTORCYCLE, SlotType.COMPACT, SlotType.STANDARD],
    VehicleCategory.COMPACT: [SlotType.COMPACT, SlotType.STANDARD, SlotType.LARGE],
    VehicleCategory.SEDAN: [SlotType.STANDARD, SlotType.LARGE, SlotType.EV_CHARGING],
    VehicleCategory.SUV: [SlotType.LARGE, SlotType.STANDARD, SlotType.EV_CHARGING],
    VehicleCategory.VAN: [SlotType.LARGE],
    VehicleCategory.EV: [SlotType.EV_CHARGING, SlotType.STANDARD, SlotType.LARGE],
    VehicleCategory.ACCESSIBLE: [SlotType.ACCESSIBLE, SlotType.LARGE, SlotType.STANDARD],
}

VEHICLE_MIN_CLEARANCE_CM: Dict[VehicleCategory, int] = {
    VehicleCategory.MOTORCYCLE: 180,
    VehicleCategory.COMPACT: 190,
    VehicleCategory.SEDAN: 200,
    VehicleCategory.SUV: 215,
    VehicleCategory.VAN: 235,
    VehicleCategory.EV: 205,
    VehicleCategory.ACCESSIBLE: 220,
}


def is_slot_compatible(
    vehicle_category: VehicleCategory,
    slot: ParkingSlot,
    floor: Floor,
) -> bool:
    """Validate physical clearance and slot type compatibility."""
    if not floor.is_active:
        return False
    min_clearance = VEHICLE_MIN_CLEARANCE_CM[vehicle_category]
    if floor.height_clearance_cm < min_clearance:
        return False
    allowed_types = VEHICLE_SLOT_COMPATIBILITY[vehicle_category]
    return slot.slot_type in allowed_types


def _compute_floor_occupancy_ratios(db: Session) -> Dict[int, float]:
    """Calculate current occupancy ratio (0..1) per floor for load balancing."""
    slots = db.scalars(select(ParkingSlot)).all()
    totals: Dict[int, int] = {}
    occupied: Dict[int, int] = {}
    for s in slots:
        totals[s.floor_id] = totals.get(s.floor_id, 0) + 1
        if s.status in (SlotStatus.OCCUPIED, SlotStatus.RESERVED):
            occupied[s.floor_id] = occupied.get(s.floor_id, 0) + 1
    return {
        fid: (occupied.get(fid, 0) / total) if total > 0 else 1.0
        for fid, total in totals.items()
    }


def rank_available_slots(
    db: Session,
    criteria: AllocationCriteria,
    limit: int = 5,
    exclude_slot_ids: Set[int] | None = None,
) -> List[SlotRecommendation]:
    """Rank available parking slots by multi-factor operational score."""
    excluded = exclude_slot_ids or set()
    occupancy_by_floor = _compute_floor_occupancy_ratios(db)

    stmt = (
        select(ParkingSlot)
        .options(joinedload(ParkingSlot.floor), joinedload(ParkingSlot.zone))
        .where(ParkingSlot.status == SlotStatus.AVAILABLE)
    )
    candidates = list(db.scalars(stmt).all())

    allowed_types = VEHICLE_SLOT_COMPATIBILITY[criteria.vehicle_category]
    scored: List[Tuple[float, SlotRecommendation]] = []

    for slot in candidates:
        if slot.id in excluded:
            continue
        floor: Floor = slot.floor
        zone: Zone = slot.zone
        if not is_slot_compatible(criteria.vehicle_category, slot, floor):
            continue

        if criteria.needs_ev_charger and not slot.has_ev_charger:
            continue

        score = 50.0
        reasons: List[str] = []

        # 1. Slot type fit
        type_rank = allowed_types.index(slot.slot_type)
        if type_rank == 0:
            score += 24.0
            reasons.append(f"Exact {slot.slot_type.value} bay match")
        elif type_rank == 1:
            score += 10.0
            reasons.append(f"Compatible {slot.slot_type.value} bay")
        else:
            score += 2.0

        # 2. EV priority / conservation (save EV bays for EVs when possible)
        if criteria.vehicle_category == VehicleCategory.EV and slot.has_ev_charger:
            score += 20.0
            reasons.append("Dedicated EV charger bay")
        elif criteria.vehicle_category != VehicleCategory.EV and slot.has_ev_charger:
            score -= 22.0

        # 3. Accessible priority
        if criteria.vehicle_category == VehicleCategory.ACCESSIBLE and slot.slot_type == SlotType.ACCESSIBLE:
            score += 30.0
            reasons.append("Accessible priority bay")

        # 4. Preferred floor
        if criteria.preferred_floor_id is not None:
            if slot.floor_id == criteria.preferred_floor_id:
                score += 22.0
                reasons.append(f"Matches preferred floor {floor.code}")
            else:
                score -= 5.0
        else:
            # Slight preference for lower travel distance from Ground (level_order=0)
            score -= abs(floor.level_order) * 2.5

        # 5. Covered parking preference
        if criteria.needs_covered:
            if slot.is_covered:
                score += 12.0
                reasons.append("Covered deck")
            else:
                score -= 18.0

        # 6. Elevator / Exit proximity
        if criteria.prefer_near_elevator:
            elev_bonus = max(0.0, (40.0 - slot.distance_to_elevator_m) * 0.45)
            score += elev_bonus
            if slot.distance_to_elevator_m <= 18.0:
                reasons.append("Close to elevator core")

        if criteria.prefer_near_exit:
            exit_bonus = max(0.0, (50.0 - slot.distance_to_exit_m) * 0.40)
            score += exit_bonus
            if slot.distance_to_exit_m <= 22.0:
                reasons.append("Express exit lane")

        # 7. Floor load-balancing (reward less congested floors)
        occ_ratio = occupancy_by_floor.get(slot.floor_id, 0.5)
        balance_bonus = (1.0 - occ_ratio) * 14.0
        score += balance_bonus
        if occ_ratio < 0.55:
            reasons.append(f"Low congestion on {floor.code}")

        # 8. Sensor reliability bonus
        if slot.sensor_online and slot.sensor_health >= 95.0:
            score += 4.0
        elif not slot.sensor_online:
            score -= 10.0

        rec = SlotRecommendation(
            slot_id=slot.id,
            slot_code=slot.slot_code,
            floor_id=floor.id,
            floor_code=floor.code,
            zone_code=zone.code,
            slot_type=slot.slot_type,
            has_ev_charger=slot.has_ev_charger,
            is_covered=slot.is_covered,
            distance_to_elevator_m=slot.distance_to_elevator_m,
            distance_to_exit_m=slot.distance_to_exit_m,
            score=round(score, 2),
            reasons=reasons[:4] if reasons else ["Standard availability"],
        )
        scored.append((score, rec))

    scored.sort(key=lambda item: item[0], reverse=True)
    return [item[1] for item in scored[:limit]]


def select_best_slot(db: Session, criteria: AllocationCriteria) -> SlotRecommendation:
    """Return the single highest-scoring available slot or raise SlotUnavailableError."""
    recs = rank_available_slots(db, criteria, limit=1)
    if not recs:
        raise SlotUnavailableError(
            f"No available compatible slot for vehicle category {criteria.vehicle_category.value}"
        )
    return recs[0]
