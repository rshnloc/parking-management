"""End-to-end API tests for parking lifecycle, EV load balancing, reservations, maintenance, and analytics."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_and_floors_endpoint(client: TestClient):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"

    floors_resp = client.get("/api/floors")
    assert floors_resp.status_code == 200
    floors = floors_resp.json()
    assert len(floors) == 6
    assert [f["code"] for f in floors] == ["B2", "B1", "G", "L1", "L2", "L3"]

    detail_resp = client.get(f"/api/floors/{floors[0]['id']}")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert len(detail["zones"]) == 3
    assert detail["total_slots"] == sum(z["total_slots"] for z in detail["zones"])


def test_checkin_relocate_quote_and_checkout_lifecycle(client: TestClient):
    # 1. Check in a vehicle
    checkin_resp = client.post(
        "/api/parking/check-in",
        json={
            "vehicle_tag": "TAG-TST01",
            "vehicle_category": "SEDAN",
            "entry_gate_code": "GATE-IN-N",
            "prefer_near_elevator": True,
        },
    )
    assert checkin_resp.status_code == 201
    data = checkin_resp.json()
    ticket_code = data["ticket"]["ticket_code"]
    original_slot_id = data["ticket"]["slot_id"]
    assert data["gate_opened"] == "GATE-IN-N"

    # 2. Duplicate check-in for same tag fails cleanly
    dup_resp = client.post(
        "/api/parking/check-in",
        json={
            "vehicle_tag": "TAG-TST01",
            "vehicle_category": "SEDAN",
        },
    )
    assert dup_resp.status_code == 422

    # 3. Find another available standard slot and relocate
    avail_resp = client.get("/api/slots", params={"status": "AVAILABLE"})
    assert avail_resp.status_code == 200
    alt_slot = next(
        s for s in avail_resp.json()
        if s["id"] != original_slot_id and s["slot_type"] == "STANDARD"
    )
    reloc_resp = client.post(
        f"/api/parking/tickets/{ticket_code}/relocate",
        json={"target_slot_id": alt_slot["id"], "reason": "Test move"},
    )
    assert reloc_resp.status_code == 200
    assert reloc_resp.json()["slot_id"] == alt_slot["id"]

    # 4. Quote & checkout
    quote_resp = client.get(f"/api/parking/tickets/{ticket_code}/quote")
    assert quote_resp.status_code == 200
    assert quote_resp.json()["breakdown"]["grace_applied"] is True

    checkout_resp = client.post(
        f"/api/parking/tickets/{ticket_code}/checkout",
        json={"exit_gate_code": "GATE-OUT-E", "payment_method": "CARD_TERMINAL"},
    )
    assert checkout_resp.status_code == 200
    assert checkout_resp.json()["ticket"]["status"] == "COMPLETED"


def test_ev_checkin_charging_and_floor_load_balancing(client: TestClient):
    # Check in EV requesting charger
    checkin = client.post(
        "/api/parking/check-in",
        json={
            "vehicle_tag": "TAG-EV999",
            "vehicle_category": "EV",
            "needs_ev_charger": True,
            "start_ev_charging": True,
        },
    )
    assert checkin.status_code == 201
    tcode = checkin.json()["ticket"]["ticket_code"]
    slot_id = checkin.json()["ticket"]["slot_id"]

    # Verify charger is active
    chargers_resp = client.get("/api/ev/chargers")
    assert chargers_resp.status_code == 200
    charger = next(c for c in chargers_resp.json() if c["slot_id"] == slot_id)
    assert charger["status"] in ("CHARGING", "THROTTLED")
    assert charger["allocated_power_kw"] > 0

    # Stop charger
    stop_resp = client.post(f"/api/ev/chargers/{charger['id']}/stop")
    assert stop_resp.status_code == 200
    assert stop_resp.json()["status"] == "IDLE"

    # Restart charger
    start_resp = client.post(
        f"/api/ev/chargers/{charger['id']}/start",
        json={"target_soc_pct": 85, "requested_kw": 22.0},
    )
    assert start_resp.status_code == 200
    assert start_resp.json()["status"] in ("CHARGING", "THROTTLED")

    # Checkout releases EV bay
    out_resp = client.post(
        f"/api/parking/tickets/{tcode}/checkout",
        json={"exit_gate_code": "GATE-OUT-E", "payment_method": "MOBILE_PAY"},
    )
    assert out_resp.status_code == 200


def test_reservation_create_checkin_and_cancel(client: TestClient):
    # Create reservation and check in
    res1 = client.post(
        "/api/reservations",
        json={
            "vehicle_tag": "TAG-RES11",
            "vehicle_category": "SEDAN",
            "duration_hours": 4,
            "notes": "Priority arrival",
        },
    )
    assert res1.status_code == 201
    rcode1 = res1.json()["reservation_code"]

    conv = client.post(f"/api/reservations/{rcode1}/check-in")
    assert conv.status_code == 200
    assert conv.json()["ticket"]["reservation_id"] == res1.json()["id"]

    # Create second reservation and cancel
    res2 = client.post(
        "/api/reservations",
        json={
            "vehicle_tag": "TAG-RES22",
            "vehicle_category": "SUV",
            "duration_hours": 2,
        },
    )
    assert res2.status_code == 201
    rcode2 = res2.json()["reservation_code"]
    cancel_resp = client.post(f"/api/reservations/{rcode2}/cancel")
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["status"] == "CANCELLED"


def test_maintenance_locks_and_restores_slot(client: TestClient):
    avail_resp = client.get("/api/slots", params={"status": "AVAILABLE"})
    target = avail_resp.json()[0]

    wo_resp = client.post(
        "/api/maintenance",
        json={
            "target_type": "SLOT",
            "floor_id": target["floor_id"],
            "slot_id": target["id"],
            "priority": "HIGH",
            "summary": "Surface sensor recalibration test",
            "lock_target": True,
        },
    )
    assert wo_resp.status_code == 201
    wocode = wo_resp.json()["work_order_code"]

    # Verify slot is now MAINTENANCE
    slots_after = client.get("/api/slots", params={"floor_id": target["floor_id"]}).json()
    locked_slot = next(s for s in slots_after if s["id"] == target["id"])
    assert locked_slot["status"] == "MAINTENANCE"

    # Resolve work order -> restores AVAILABLE
    res_resp = client.patch(
        f"/api/maintenance/{wocode}",
        json={"status": "RESOLVED", "resolution_notes": "Calibrated and verified"},
    )
    assert res_resp.status_code == 200
    assert res_resp.json()["status"] == "RESOLVED"

    slots_restored = client.get("/api/slots", params={"floor_id": target["floor_id"]}).json()
    restored_slot = next(s for s in slots_restored if s["id"] == target["id"])
    assert restored_slot["status"] == "AVAILABLE"


def test_analytics_pricing_and_simulation_tick(client: TestClient):
    dash = client.get("/api/analytics/dashboard")
    assert dash.status_code == 200
    d = dash.json()
    assert d["total_slots"] > 200
    assert len(d["occupancy_by_floor"]) == 6
    assert len(d["hourly_trend"]) == 24
    assert len(d["occupancy_forecast"]) == 6

    est = client.post(
        "/api/pricing/estimate",
        json={
            "vehicle_category": "EV",
            "duration_minutes": 95,
            "ev_kwh_consumed": 15.0,
            "simulate_peak": True,
        },
    )
    assert est.status_code == 200
    assert est.json()["total_fee"] > 0

    tick = client.post("/api/simulation/tick")
    assert tick.status_code == 200
    assert tick.json()["status"]["ticks_executed"] >= 1
