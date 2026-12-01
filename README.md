# TravelFlow AI — Personal Autonomous Travel Companion

TravelFlow AI is a multi-agent autonomous travel companion built with **React + TypeScript + Vite + Tailwind CSS + Leaflet** on the frontend and **Python + FastAPI + SQLAlchemy + Alembic + NetworkX + OR-Tools** on the backend.

It is architected as a coordinated 6-agent system with registered tools, structured Pydantic agent responses, human-in-the-loop approvals, itinerary version preservation, and full audit logging — with zero paid external AI APIs (`DeterministicLocalProvider` behind a pluggable `BaseModelProvider` interface).

---

## Six Specialised Agents

1. **Personal Preference Agent** (`personal_preference_agent`) — Manages traveller profiles and strictly separates `explicit` user choices from `inferred` cues (with confidence & evidence).
2. **Trip Planning Agent** (`trip_planning_agent`) — Builds multi-day constraint-aware itineraries using **NetworkX** spatial place graphs and **OR-Tools CP-SAT** optimization, plus live schedule conflict detection.
3. **Budget Management Agent** (`budget_management_agent`) — Estimates trip expenses, tracks actual spend, detects budget overruns, and recommends concrete cost-saving adjustments.
4. **Disruption Monitoring Agent** (`disruption_monitoring_agent`) — Processes simulated synthetic flight status changes, manual alerts, and uploaded UTF-8 `.txt`/`.json` cancellation notices, clearly distinguishing simulated data from user-supplied or live data.
5. **Itinerary Replanning Agent** (`itinerary_replanning_agent`) — Generates alternative recovery itineraries with cost/time deltas and original-vs-revised diffs; requires explicit traveller approval before updating the master itinerary, always preserving historical versions.
6. **Personal Travel Assistant Agent** (`personal_travel_assistant_agent`) — Generates daily schedule briefings, climate-aware packing lists, interactive travel checklists, reminders, and trip summaries.

---

## Architecture & Database (20 Tables)

- **Frontend (`frontend/`)**: React 18, TypeScript, Vite, Tailwind CSS, shadcn/ui-style primitives, React Router, TanStack Query, Leaflet.
- **Backend (`backend/`)**: FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic migrations (`backend/alembic/versions/`), NetworkX, OR-Tools, `CentralOrchestrator`, `AgentRegistry`, `ToolRegistry`, `TaskManager`, `ApprovalManager`.
- **Database**: SQLite (`travelflow.db`) by default, using PostgreSQL-compatible SQLAlchemy types and Alembic batch mode.
  - Tables: `users`, `traveller_preferences`, `trips`, `trip_members`, `destinations`, `places`, `activities`, `itinerary_days`, `itinerary_items`, `itinerary_versions`, `budgets`, `expenses`, `travel_events`, `disruption_cases`, `recovery_options`, `approvals`, `notifications`, `agent_runs`, `agent_tasks`, `audit_logs`.

---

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

Open http://127.0.0.1:5173/ (API docs at http://127.0.0.1:8000/docs).

---

## Testing & Synthetic Evaluation Suite

```powershell
# Backend unit, integration & synthetic evaluation tests (Pytest + HTTPX)
cd backend
.venv\Scripts\pytest.exe

# Standalone 10-step synthetic Dubai evaluation CLI
.venv\Scripts\python.exe -m app.eval.synthetic_eval

# Frontend typecheck, production build & Playwright E2E suite
cd frontend
npm run typecheck
npm run build
npx playwright test
```

---

## Implementation Phases

- **Phase 1 — Project foundation, database and UI**: **Completed**
- **Phase 2 — Traveller profile and preferences**: **Completed** (`PersonalPreferenceAgent`, `PreferenceToolBox`, `/api/v1/travellers/*`, Onboarding, Profile, and Explicit vs. Inferred Preferences UI)
- **Phase 3 — Trip planning**: **Completed** (`TripPlanningAgent`, `TripToolBox`, NetworkX route graph, OR-Tools CP-SAT scheduler, conflict detector, `/api/v1/trips/*`, Trip Creation, Itinerary Management, and Trip History UI)
- **Phase 4 — Budget and maps**: **Completed** (`BudgetManagementAgent`, `BudgetToolBox`, `/api/v1/trips/{id}/budget*`, `/api/v1/trips/{id}/expenses*`, `/api/v1/trips/{id}/map`, Budget Management & Leaflet Interactive Map UI)
- **Phase 5 — Agent orchestration**: **Completed** (`CentralOrchestrator`, `AgentRegistry`, `ToolRegistry`, `TaskManager`, `ApprovalManager`, `PersonalTravelAssistantAgent`, `/api/v1/orchestrator/*`, `/api/v1/audit-logs`, Travel Assistant & Agent Activity UI)
- **Phase 6 — Disruption management**: **Completed** (`DisruptionMonitoringAgent`, `DisruptionToolBox`, synthetic simulation, manual entry, notice upload parsing, `/api/v1/trips/{id}/disruptions*`, `/api/v1/notifications*`, Disruptions & Notifications UI)
- **Phase 7 — Itinerary replanning and approvals**: **Completed** (`ItineraryReplanningAgent`, `/api/v1/trips/{id}/replan`, `/api/v1/approvals*`, Original vs. Revised comparison, human approval gate, version preservation)
- **Phase 8 — Testing, bug fixing and documentation**: **Completed** (10-step repeatable synthetic Dubai evaluation suite, negative/edge-case tests, full Playwright E2E walkthrough, and documentation)
