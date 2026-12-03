# StrataPark — Multi-Floor Parking Management System

A full-stack **Python (FastAPI + SQLAlchemy + SQLite + WebSockets)** and **React (TypeScript + Vite)** multi-floor parking operations platform requiring **no Docker**.

## Privacy & Security Posture
- **Zero credentials**: No API keys, passwords, private keys, or session tokens are stored in source or config files.
- **Zero PII**: No personal names, email addresses, phone numbers, government IDs, financial card numbers, or health data exist anywhere in models, seed data, or UI. Vehicles and facility passes use synthetic operational identifiers (`TAG-xxxx`, `PASS-xxxx`, `TKT-xxxx`).

## Architecture Overview
- **Multi-Floor Topology (6 Decks, 3 Zones per Deck)**:
  - `B2` (Basement Level 2), `B1` (Basement Level 1), `G` (Ground Arrival Deck), `L1` (Elevated Deck 1), `L2` (Elevated Deck 2), `L3` (Rooftop Solar Deck)
  - Slot categories: `STANDARD`, `COMPACT`, `LARGE`, `EV_CHARGING`, `ACCESSIBLE`, `MOTORCYCLE`
- **Weighted Slot Allocation Engine** (`backend/app/services/allocation_engine.py`):
  - Enforces physical floor clearance (e.g., utility vans require ≥235 cm) and vehicle-to-bay compatibility
  - Scores elevator/exit proximity, covered deck preference, EV charger preservation, and cross-floor congestion balancing
- **Dynamic Multi-Tier Pricing Engine** (`backend/app/services/pricing_engine.py`):
  - Grace period, 30-minute billing increments, peak-hour & weekend multipliers, 80%+ facility surge multiplier, EV kWh metering, pass discounts, daily max cap, and lost-ticket settlement
- **EV Load Balancer** (`backend/app/services/ev_service.py`):
  - Enforces per-floor transformer kW budgets and proportionally throttles active EVSE bays when aggregate demand exceeds capacity
- **Live Telemetry & Traffic Simulator** (`backend/app/services/simulation_service.py`, `/ws/live`):
  - Real-time WebSocket updates for arrivals, exits, EV charging progression, gate barriers, and maintenance locks

## Running Locally (No Docker)

### One-command launch
```bash
chmod +x run.sh
./run.sh
```
- Frontend UI: `http://127.0.0.1:5173`
- Backend API & Swagger Docs: `http://127.0.0.1:8000/docs`

### Manual setup
```bash
# Terminal 1: Backend
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2: Frontend
cd frontend
npm install
npm run dev
```

## Running Tests & Build Checks
```bash
# Backend unit & API integration tests
cd backend && .venv/bin/pytest -v

# Frontend TypeScript check & production build
cd frontend && npm run build
```
