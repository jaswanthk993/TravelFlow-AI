# TravelFlow AI — Personal Autonomous Travel Companion

TravelFlow AI is a multi-agent autonomous travel planning and disruption recovery application built with **React + TypeScript + Vite + Tailwind CSS** on the frontend and **Python + FastAPI + SQLAlchemy + Alembic** on the backend.

## Architecture Overview

- **Frontend (`frontend/`)**: React 18, TypeScript, Vite, Tailwind CSS, shadcn/ui-style primitives, React Router, TanStack Query, and Leaflet (map stack installed for Phase 4).
- **Backend (`backend/`)**: FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic migrations, NetworkX, OR-Tools, and a pluggable `BaseModelProvider` interface (`deterministic_local` default — zero paid external AI APIs).
- **Database**: SQLite (`travelflow.db`) for local development, using SQLAlchemy types and Alembic batch configuration compatible with PostgreSQL.

## Database Schema (20 Tables)

All 20 relational tables are managed via Alembic migrations in `backend/alembic/versions/`:

- `users`, `traveller_preferences`
- `destinations`, `places`, `activities`
- `trips`, `trip_members`, `itinerary_versions`, `itinerary_days`, `itinerary_items`
- `budgets`, `expenses`
- `travel_events`, `disruption_cases`, `recovery_options`, `approvals`, `notifications`
- `agent_runs`, `agent_tasks`, `audit_logs`

## Local Setup & Running

### 1. Backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\pip.exe install -r requirements.txt
.venv\Scripts\alembic.exe upgrade head
.venv\Scripts\python.exe -m app.db.seed_cli
.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

### 2. Frontend

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api/*` requests to `http://127.0.0.1:8000`.

### 3. Tests

```powershell
# Backend tests
cd backend
.venv\Scripts\pytest.exe

# Frontend typecheck, build & E2E smoke test
cd frontend
npm run typecheck
npm run build
npx playwright test
```

## Implementation Phases

- **Phase 1 — Project foundation, database and UI**: **Completed**
- **Phase 2 — Traveller profile and preferences**: **Completed** (`PersonalPreferenceAgent`, `PreferenceToolBox`, `/api/v1/travellers/*`, Onboarding, Profile, and Explicit vs. Inferred Preferences UI)
- **Phase 3 — Trip planning**: **Completed** (`TripPlanningAgent`, `TripToolBox`, NetworkX route graph, OR-Tools CP-SAT scheduler, conflict detector, `/api/v1/trips/*`, Trip Creation, Itinerary Management, and Trip History UI)
- **Phase 4 — Budget and maps**: **Completed** (`BudgetManagementAgent`, `BudgetToolBox`, `/api/v1/trips/{id}/budget*`, `/api/v1/trips/{id}/expenses*`, `/api/v1/trips/{id}/map`, Budget Management & Leaflet Interactive Map UI)
- **Phase 5 — Agent orchestration**: **Completed** (`CentralOrchestrator`, `AgentRegistry`, `ToolRegistry`, `TaskManager`, `ApprovalManager`, `PersonalTravelAssistantAgent`, `/api/v1/orchestrator/*`, `/api/v1/audit-logs`, Travel Assistant & Agent Activity UI)
- **Phase 6 — Disruption management**: **Completed** (`DisruptionMonitoringAgent`, `DisruptionToolBox`, synthetic simulation, manual entry, notice upload parsing, `/api/v1/trips/{id}/disruptions*`, `/api/v1/notifications*`, Disruptions & Notifications UI)
- **Phase 7 — Itinerary replanning and approvals**: **Completed** (`ItineraryReplanningAgent`, `/api/v1/trips/{id}/replan`, `/api/v1/approvals*`, Original vs. Revised comparison, human approval gate, version preservation)
- **Phase 8 — Testing, bug fixing and documentation**: Pending
