# TravelFlow AI — Personal Autonomous Multi-Agent Travel Companion

**TravelFlow AI** is an enterprise-structured, multi-agent autonomous travel planning, budgeting, disruption monitoring, and approval-gated itinerary replanning platform. Built as a coordinated six-agent system rather than a single-prompt chatbot, it combines graph-based spatial routing (**NetworkX**), constraint-satisfaction scheduling (**Google OR-Tools CP-SAT**), version-preserving relational persistence (**SQLAlchemy 2.0 + Alembic**), and a responsive **React + TypeScript + Leaflet** traveller workspace.

> [!IMPORTANT]
> **Zero-Cost & Safety-First Architecture:** TravelFlow AI operates without paid services or mandatory external AI APIs using a pluggable `BaseModelProvider` (`DeterministicLocalProvider` by default). All simulated flight schedules, venues, and prices are explicitly flagged (`is_synthetic=True`), no external bookings are ever fabricated, and confirmed master itineraries are never modified without explicit human approval.

---

## Table of Contents

1. [Architecture Overview](#1-architecture-overview)
2. [Six Specialised Agents](#2-six-specialised-agents)
3. [Orchestration, Tooling & Safety Contracts](#3-orchestration-tooling--safety-contracts)
4. [Relational Database Schema (20 Tables)](#4-relational-database-schema-20-tables)
5. [Frontend Application Modules](#5-frontend-application-modules)
6. [REST API Reference (`/api/v1`)](#6-rest-api-reference-apiv1)
7. [Technology Stack & Repository Structure](#7-technology-stack--repository-structure)
8. [Installation & Local Development](#8-installation--local-development)
9. [PostgreSQL Migration Compatibility](#9-postgresql-migration-compatibility)
10. [10-Step Dubai Demonstration Scenario](#10-10-step-dubai-demonstration-scenario)
11. [Testing & Synthetic Evaluation Suite](#11-testing--synthetic-evaluation-suite)
12. [Implementation Phases Ledger](#12-implementation-phases-ledger)

---

## 1. Architecture Overview

```mermaid
flowchart TB
    UI["React 18 + TypeScript + Tailwind + Leaflet UI"] -->|"HTTP / JSON (/api/v1)"| API["FastAPI REST Gateway"]

    subgraph Orchestration["Central Multi-Agent Orchestration Layer"]
        Orch["CentralOrchestrator & WorkflowManager"]
        AReg["AgentRegistry (6 Agents)"]
        TReg["ToolRegistry (11 Registered Tools)"]
        TaskMgr["TaskManager (AgentRun / AgentTask)"]
        AppMgr["ApprovalManager (Human-in-the-Loop Gate)"]
    end

    API --> Orch
    API --> Agents
    Orch --> AReg
    Orch --> TReg
    Orch --> TaskMgr
    Orch --> AppMgr

    subgraph Agents["Specialised Autonomous Agents"]
        A1["1. Personal Preference Agent"]
        A2["2. Trip Planning Agent"]
        A3["3. Budget Management Agent"]
        A4["4. Disruption Monitoring Agent"]
        A5["5. Itinerary Replanning Agent"]
        A6["6. Personal Travel Assistant Agent"]
    end

    A2 --> NX["NetworkX Spatial Place Graph"]
    A2 --> OR["OR-Tools CP-SAT Scheduler"]
    Agents --> MP["BaseModelProvider (DeterministicLocalProvider / Future LLM)"]
    Agents --> DB[("SQLAlchemy 2.0 + Alembic (SQLite / PostgreSQL)")]
    TaskMgr --> DB
    AppMgr --> DB
```

### Core Design Tenets

- **Multi-Agent Separation of Concerns:** Each domain (preferences, planning, budgeting, disruption monitoring, replanning, daily assistance) is encapsulated in its own agent class with dedicated registered toolboxes.
- **Pluggable Model Provider Interface:** Defined in `backend/app/providers/base.py` (`BaseModelProvider`, `ModelCompletionRequest`, `ModelCompletionResponse`), enabling future LLM backends to be swapped in via `TRAVELFLOW_MODEL_PROVIDER` without altering orchestration or database contracts.
- **Immutable Version Lineage:** Previous itinerary versions (`itinerary_versions`) are preserved in full (`approved` → `superseded` / `rejected`), never overwritten when replanning.
- **Auditability & Evidence Provenance:** State-changing actions write structured before/after snapshots and source labels into `audit_logs`.

---

## 2. Six Specialised Agents

| # | Agent | Module | Key Capabilities |
| :- | :--- | :--- | :--- |
| 1 | **Personal Preference Agent** (`personal_preference_agent`) | `backend/app/agents/preference_agent.py` | Onboarding orchestration, CRUD on traveller preferences, strict separation of `explicit` (`confidence=1.0`) vs. `inferred` (`confidence < 1.0`, with `evidence_text`) cues; inferred passes never overwrite explicit choices. |
| 2 | **Trip Planning Agent** (`trip_planning_agent`) | `backend/app/agents/planning_agent.py` | Multi-day itinerary generation using NetworkX route ordering and OR-Tools CP-SAT optimization across opening hours, transit time, duration, pace, and budget; conflict detection and per-stop recommendation rationales. |
| 3 | **Budget Management Agent** (`budget_management_agent`) | `backend/app/agents/budget_agent.py` | Estimates trip costs from itinerary items, tracks actual vs. estimated expenses across 7 categories, calculates remaining balances and utilization %, detects threshold/limit overruns, and recommends concrete activity swaps. |
| 4 | **Disruption Monitoring Agent** (`disruption_monitoring_agent`) | `backend/app/agents/disruption_agent.py` | Processes synthetic flight simulations, manual disruption reports, and UTF-8 `.txt`/`.json` cancellation notice uploads (`<= 256 KB`), identifies affected itinerary activities, creates alerts, and discloses data provenance (`synthetic`, `manual_input`, `uploaded_document`, `verified_live`). |
| 5 | **Itinerary Replanning Agent** (`itinerary_replanning_agent`) | `backend/app/agents/replanning_agent.py` | Analyses impacted itinerary items, generates multiple alternative `ItineraryVersion` candidates (`status="proposed"`), computes cost/time deltas and item-level diffs, and enforces traveller approval before updating `trip.active_version_id`. |
| 6 | **Personal Travel Assistant Agent** (`personal_travel_assistant_agent`) | `backend/app/agents/assistant_agent.py` | Builds daily schedule digests, climate- and activity-aware packing lists, pre-trip checklists, timed departure reminders, and executive trip summaries. |

---

## 3. Orchestration, Tooling & Safety Contracts

### Standard Structured `AgentResponse` Schema

Every agent invocation conforms to the Pydantic `AgentResponse` contract (`backend/app/schemas/agent.py`):

| Field | Type | Purpose |
| :--- | :--- | :--- |
| `agent_name` | `str` | Canonical agent identifier from `AgentRegistry`. |
| `status` | `Literal["success", "partial", "needs_input", "awaiting_approval", "error"]` | Execution outcome state. |
| `result` | `Dict[str, Any]` | Machine-readable structured output passed between orchestrator tasks. |
| `evidence` | `List[EvidenceItem]` | Source provenance (`source`, `detail`, `is_synthetic`). |
| `warnings` | `List[str]` | Budget, conflict, synthetic-data, or safety notices. |
| `confidence` | `float \| None` | Normalized confidence score (`0.0`–`1.0`). |
| `requires_approval` | `bool` | Signals whether `ApprovalManager` must gate downstream state activation. |
| `next_action` | `str \| None` | Recommended follow-up workflow step. |

### Reliability & Safety Guardrails

- **No Fabricated Bookings or Live Feeds:** Synthetic flights (`SYN-EK501`, `SYN-EK502`) and hotel stays carry `booking_status="unbooked_plan"` and `is_synthetic=True`.
- **Approval-Gated Mutations:** `ItineraryReplanningAgent` sets `requires_approval=True` and delegates to `ApprovalManager`. Rejecting a proposal keeps the original confirmed itinerary intact (`v1`); approving promotes the revised version (`v2`/`v3`) and marks the prior version `superseded`.
- **Upload & Input Validation:** All API payloads use strict Pydantic v2 validation; uploaded cancellation notices are checked for non-empty content, UTF-8 decoding, and a `256 KB` size limit.
- **Graceful Orchestration Failure Handling:** Missing or invalid runtime context inside `CentralOrchestrator` records `status="failed"` and `error_message` on `AgentTask` and `AgentRun` without crashing the API.

---

## 4. Relational Database Schema (20 Tables)

All 20 relational tables are defined in `backend/app/models/` with UUID primary keys, foreign keys (`PRAGMA foreign_keys=ON` for SQLite), check/unique constraints, indexes, and UTC timestamps, managed via Alembic migration `backend/alembic/versions/8eec0cfdb7b3_initial_schema.py`:

| Domain | Tables |
| :--- | :--- |
| **Traveller & Preferences** | `users`, `traveller_preferences` |
| **Destination Catalog** | `destinations`, `places`, `activities` |
| **Trips & Versioned Itineraries** | `trips`, `trip_members`, `itinerary_versions`, `itinerary_days`, `itinerary_items` |
| **Budget & Ledger** | `budgets`, `expenses` |
| **Disruptions & Governance** | `travel_events`, `disruption_cases`, `recovery_options`, `approvals`, `notifications` |
| **Agent Telemetry & Audit** | `agent_runs`, `agent_tasks`, `audit_logs` |

---

## 5. Frontend Application Modules

| Module | Route | Component | Highlights |
| :--- | :--- | :--- | :--- |
| **Dashboard** | `/` | `DashboardPage.tsx` | Live API/DB health telemetry, schema inspector, synthetic catalog counts, and module launchpad. |
| **Onboarding** | `/onboarding` | `OnboardingPage.tsx` | Traveller profile creation, interest chips, ₹ budget, transport/pace, note inference, and 1-click Demo Traveller loader. |
| **Traveller Profile** | `/profile` | `ProfilePage.tsx` | Profile editor, multi-profile switcher, and explicit vs. inferred preference counts. |
| **Personal Preferences** | `/preferences` | `PreferencesPage.tsx` | Filterable Explicit vs. Inferred preference cards, note inference trigger, promote-to-explicit, edit, pause, and delete. |
| **Trip Creation** | `/trips/new` | `TripCreatePage.tsx` | Multi-day trip builder + 1-click 5-day Dubai Demo Trip generator. |
| **Itinerary Management** | `/itinerary` | `ItineraryPage.tsx` | Day-by-day timeline, version selector (`v1`, `v2`, ...), live conflict detector banner, inline time editor, custom stop form. |
| **Interactive Map** | `/map` | `MapPage.tsx` | Interactive Leaflet map with day filter, colour-coded route polylines, marker popups, and offline-safe cartographic tile layer (plus optional OSM tiles). |
| **Budget Management** | `/budget` | `BudgetPage.tsx` | ₹ budget summary, utilization bar, category allocation chart, overrun alerts, cost-saving swap cards, and expense ledger CRUD. |
| **Travel Assistant** | `/assistant` | `AssistantPage.tsx` | Trip summary, interactive checklist, categorized packing list, departure reminders, and daily schedule digest. |
| **Disruption Management** | `/disruptions` | `DisruptionsPage.tsx` | Synthetic flight cancellation/delay simulator, manual disruption logger, notice file uploader, and affected activity inspector. |
| **Itinerary Replanning** | `/replanning` | `ReplanningPage.tsx` | Original vs. revised comparison cards, cost/transit deltas, item-level diff view, and confirmation dialog for approval/rejection. |
| **Approval Management** | `/approvals` | `ApprovalsPage.tsx` | Pending & historical approval queue with decision notes and audit confirmation. |
| **Notifications** | `/notifications` | `NotificationsPage.tsx` | Disruption and approval alert center with unread state and deep-links. |
| **Trip History** | `/history` | `HistoryPage.tsx` | Saved trips overview with version counts and direct itinerary navigation. |
| **Agent Activity** | `/agents` | `AgentsPage.tsx` | Multi-agent orchestrator runner, 6-agent & tool registry cards, per-task execution trace, and audit log feed. |

---

## 6. REST API Reference (`/api/v1`)

| Domain | Method & Endpoint | Description |
| :--- | :--- | :--- |
| **System** | `GET /api/v1/health` | Database connectivity, dialect, and active model provider check. |
| **System** | `GET /api/v1/system/status` | Live table inspection, record counts, and module implementation roadmap. |
| **Travellers** | `GET / POST /api/v1/travellers` | List or create traveller profiles. |
| **Travellers** | `GET / PATCH /api/v1/travellers/{user_id}` | Fetch or update traveller profile details. |
| **Travellers** | `POST /api/v1/travellers/onboarding` | Complete onboarding via `PersonalPreferenceAgent`. |
| **Travellers** | `POST /api/v1/travellers/demo-profile` | Create/refresh synthetic Dubai demo traveller (`Aarav Mehta`). |
| **Preferences** | `GET / POST /api/v1/travellers/{user_id}/preferences` | List (`?source_type=explicit\|inferred`) or create preferences. |
| **Preferences** | `PATCH / DELETE /api/v1/travellers/{user_id}/preferences/{pref_id}` | Edit, promote, pause, or delete a preference. |
| **Preferences** | `POST /api/v1/travellers/{user_id}/preferences/infer` | Extract inferred cues from free-text travel notes. |
| **Destinations** | `GET /api/v1/destinations` | List seeded destinations with place & activity counts. |
| **Trips** | `GET / POST /api/v1/trips` | List trips or create a trip with NetworkX + OR-Tools v1 itinerary. |
| **Trips** | `POST /api/v1/trips/demo-dubai` | Generate 5-day solo ₹60,000 synthetic Dubai demo trip. |
| **Trips** | `GET /api/v1/trips/{trip_id}` | Full trip detail (`?version_id=...`), days, items, versions, conflicts, route metrics. |
| **Trips** | `POST /api/v1/trips/{trip_id}/generate` | Generate a new itinerary version preserving prior versions. |
| **Trips** | `POST /api/v1/trips/{trip_id}/items`, `PATCH .../items/{item_id}` | Add or reschedule itinerary items with live conflict checking. |
| **Trips** | `GET /api/v1/trips/{trip_id}/conflicts` | Evaluate schedule overlaps, opening hours, transit buffers, and budget limits. |
| **Budget & Maps** | `GET /api/v1/trips/{trip_id}/budget` | Budget overview, category breakdown, expenses, and cost savings. |
| **Budget & Maps** | `POST /api/v1/trips/{trip_id}/budget/analyze` | Invoke `BudgetManagementAgent`. |
| **Budget & Maps** | `POST /api/v1/trips/{trip_id}/expenses`, `DELETE .../expenses/{expense_id}` | Record or remove actual/estimated expenses. |
| **Budget & Maps** | `GET /api/v1/trips/{trip_id}/map` | Coordinates, markers, and day-by-day route polylines. |
| **Orchestrator** | `GET /api/v1/orchestrator/registry` | Inspect registered 6 agents and 11 tools. |
| **Orchestrator** | `GET / POST /api/v1/orchestrator/runs`, `GET .../runs/{run_id}` | Trigger or inspect multi-agent orchestrator executions. |
| **Assistant** | `GET /api/v1/trips/{trip_id}/assistant` | Daily schedules, packing list, checklist, reminders, and summary. |
| **Audit** | `GET /api/v1/audit-logs` | Inspect actor, action, entity, and source provenance logs. |
| **Disruptions** | `GET /api/v1/trips/{trip_id}/disruptions` | List disruption cases with affected itinerary items. |
| **Disruptions** | `POST /api/v1/trips/{trip_id}/disruptions/simulate` | Simulate synthetic flight cancellation or delay. |
| **Disruptions** | `POST /api/v1/trips/{trip_id}/disruptions/manual` | Submit manual disruption event. |
| **Disruptions** | `POST /api/v1/trips/{trip_id}/disruptions/upload` | Upload UTF-8 `.txt` or `.json` cancellation notice (`multipart/form-data`). |
| **Notifications** | `GET /api/v1/notifications`, `PATCH .../notifications/{id}/read` | List and acknowledge traveller notifications. |
| **Replanning** | `POST /api/v1/trips/{trip_id}/replan`, `GET .../recovery-options` | Generate and retrieve candidate recovery options with diffs. |
| **Approvals** | `GET /api/v1/approvals`, `POST /api/v1/approvals/{id}/decide` | List approvals and apply `approved` or `rejected` decisions. |

---

## 7. Technology Stack & Repository Structure

- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, shadcn/ui-style primitives (`class-variance-authority`, `tailwind-merge`, `lucide-react`), React Router v7, TanStack Query v5, Leaflet.
- **Backend:** Python 3.13, FastAPI, Pydantic v2, Pydantic Settings, SQLAlchemy 2.0, Alembic, NetworkX, OR-Tools, python-multipart.
- **Testing:** Pytest, HTTPX (`TestClient`), Playwright (`@playwright/test`).

```text
TravelFlow Ai/
├── .env.example
├── .gitignore
├── README.md
├── backend/
│   ├── alembic/
│   │   ├── env.py
│   │   └── versions/8eec0cfdb7b3_initial_schema.py
│   ├── app/
│   │   ├── agents/          # 6 specialised agents + registered toolboxes
│   │   ├── api/v1/          # FastAPI routers (system, travellers, trips, budget_maps, orchestrator, disruptions, replanning)
│   │   ├── core/            # Environment settings (TRAVELFLOW_*)
│   │   ├── db/              # SQLAlchemy Base, Session, Alembic helpers, synthetic Dubai seed
│   │   ├── eval/            # Repeatable 10-step synthetic evaluation CLI
│   │   ├── models/          # 20 relational SQLAlchemy models
│   │   ├── orchestrator/    # CentralOrchestrator, AgentRegistry, ToolRegistry, TaskManager, ApprovalManager
│   │   ├── planning/        # NetworkX place graph & OR-Tools CP-SAT scheduler + conflict detector
│   │   ├── providers/       # Pluggable BaseModelProvider & DeterministicLocalProvider
│   │   ├── schemas/         # Pydantic v2 request/response & AgentResponse schemas
│   │   └── main.py          # FastAPI app factory
│   ├── tests/               # 25 Pytest tests across Phases 1–8
│   ├── alembic.ini
│   ├── pytest.ini
│   └── requirements.txt
└── frontend/
    ├── src/
    │   ├── components/      # AppShell & UI primitives (Button, Card, Badge)
    │   ├── context/         # TravellerContext & TripContext
    │   ├── lib/             # Typed REST client & utilities
    │   └── pages/           # 15 module pages
    ├── tests/               # 8 Playwright E2E specs (phase1..phase7 + phase8_demo_e2e)
    ├── package.json
    ├── playwright.config.ts
    └── vite.config.ts
```

---

## 8. Installation & Local Development

### Prerequisites

- **Python** `3.11+` (verified on Python `3.13.14`)
- **Node.js** `18+` and **npm** (verified on Node `v26.5.0`, npm `11.17.0`)

### 1. Backend Setup

```powershell
cd backend
python -m venv .venv
.venv\Scripts\pip.exe install -r requirements.txt
.venv\Scripts\alembic.exe upgrade head
.venv\Scripts\python.exe -m app.db.seed_cli
.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
```

### 2. Frontend Setup

```powershell
cd frontend
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```

Open http://127.0.0.1:5173/ in your browser. Vite proxies `/api/*` requests to `http://127.0.0.1:8000` (override via `VITE_API_BASE_URL` or `VITE_PROXY_TARGET`). Interactive OpenAPI documentation is available at http://127.0.0.1:8000/docs.

---

## 9. PostgreSQL Migration Compatibility

TravelFlow AI uses SQLite (`sqlite:///./travelflow.db`) by default for zero-dependency local setup, while maintaining PostgreSQL compatibility via standard `String(36)` UUID keys, `Numeric(12, 2)` currency columns, timezone-aware `DateTime(timezone=True)`, `JSON` columns, explicit constraint naming conventions, and conditional SQLite `PRAGMA foreign_keys=ON` / `render_as_batch`.

To target a PostgreSQL instance:

```powershell
$env:TRAVELFLOW_DATABASE_URL="postgresql+psycopg://user:password@localhost:5432/travelflow"
cd backend
.venv\Scripts\alembic.exe upgrade head
.venv\Scripts\python.exe -m app.db.seed_cli
```

*(Install a PostgreSQL driver such as `psycopg[binary]` when connecting to PostgreSQL.)*

---

## 10. 10-Step Dubai Demonstration Scenario

The synthetic Dubai catalog (`backend/app/db/seed_dubai.py`, `1` destination, `12` places, `10` activities) powers the end-to-end demo scenario (**Destination:** Dubai, **Duration:** 5 days, **Budget:** ₹60,000, **Travellers:** 1, **Interests:** Technology, Sightseeing, Food, Shopping):

1. **Create Traveller Profile:** Onboard `Aarav Mehta` (or click **Load Dubai Demo Traveller**) with explicit interests and inferred transit/indoor cues.
2. **Generate 5-Day Itinerary:** OR-Tools + NetworkX creates conflict-free `v1` within ₹60,000 with synthetic flight anchors (`SYN-EK501`, `SYN-EK502`) and Downtown stay.
3. **Inspect Interactive Map:** View all stops, category badges, and daily route polylines on Leaflet (`/map`).
4. **Calculate Estimated Expenses:** Inspect ₹ category allocations, estimated vs. actual spend, and cost-saving suggestions (`/budget`).
5. **Simulate Flight Cancellation:** Trigger synthetic cancellation of `SYN-EK501` (`/disruptions`), explicitly marked as simulated data.
6. **Identify Affected Activities:** `DisruptionMonitoringAgent` flags impacted Day 1 arrival, check-in, and activity slots without modifying `v1`.
7. **Generate Alternative Itineraries:** `ItineraryReplanningAgent` produces candidate `v2` (rebook + shift) and `v3` (economy rebook + trim) versions (`/replanning`).
8. **Compare Original vs. Revised:** Inspect cost delta, transit time delta, and item-by-item schedule diff.
9. **Approve or Reject:** Confirm decision in the Approval dialog (`/replanning` or `/approvals`).
10. **Verify Version & Audit Preservation:** Approved version activates cleanly while `v1` remains preserved as `superseded` in `/itinerary` and `/history`, with full entries in `audit_logs` (`/agents`).

---

## 11. Testing & Synthetic Evaluation Suite

### Backend Automated Tests (25 Pytest Cases)

```powershell
cd backend
.venv\Scripts\pytest.exe
```

Covers Alembic schema creation (20 tables), FK/check constraints, preference explicit-vs-inferred separation, 5-day Dubai generation, conflict detection, budget tracking & overruns, multi-agent orchestration & failure handling, synthetic/manual/uploaded disruptions, approval/rejection workflows, version preservation, and invalid-input edge cases.

### Standalone Repeatable Synthetic Evaluation CLI

```powershell
cd backend
.venv\Scripts\python.exe -m app.eval.synthetic_eval
```

Runs the full 10-step Dubai evaluation pipeline end-to-end and outputs step-by-step `[PASS]` verification (`10/10 steps passed`).

### Frontend Build & Playwright E2E Suite (8 Specs)

```powershell
cd frontend
npm run typecheck
npm run build
npx playwright test
```

Playwright runs an isolated FastAPI backend on port `8100` and Vite dev server on port `5174` across `phase1.spec.ts`–`phase7.spec.ts` and `phase8_demo_e2e.spec.ts`, asserting zero console or page errors.

---

## 12. Implementation Phases Ledger

- **Phase 1 — Project foundation, database and UI:** Completed
- **Phase 2 — Traveller profile and preferences:** Completed
- **Phase 3 — Trip planning:** Completed
- **Phase 4 — Budget and maps:** Completed
- **Phase 5 — Agent orchestration:** Completed
- **Phase 6 — Disruption management:** Completed
- **Phase 7 — Itinerary replanning and approvals:** Completed
- **Phase 8 — Testing, bug fixing and documentation:** Completed
