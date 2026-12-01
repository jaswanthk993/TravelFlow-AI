from datetime import datetime, timezone
from typing import Dict, List

from fastapi import APIRouter, Depends
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.models import Activity, Destination, Place, Trip, User
from app.schemas.system import HealthResponse, ModuleStatusItem, SystemStatusResponse

router = APIRouter(tags=["system"])

MODULES_ROADMAP: List[ModuleStatusItem] = [
    ModuleStatusItem(
        key="foundation",
        name="Project Foundation & Database",
        phase=1,
        status="implemented",
        description="FastAPI backend, SQLAlchemy relational schema (20 tables), Alembic migrations, and React UI shell.",
    ),
    ModuleStatusItem(
        key="profile_preferences",
        name="Onboarding, Traveller Profile & Preferences",
        phase=2,
        status="implemented",
        description="Traveller onboarding, explicit vs. inferred preference tracking, and profile management.",
    ),
    ModuleStatusItem(
        key="trip_planning",
        name="Trip Creation & Multi-Day Itinerary",
        phase=3,
        status="implemented",
        description="Trip creation, constraint-aware itinerary generation, schedule conflict detection, and NetworkX/OR-Tools optimization.",
    ),
    ModuleStatusItem(
        key="budget_maps",
        name="Budget Management & Interactive Maps",
        phase=4,
        status="implemented",
        description="Budget estimation, expense tracking, cost-saving insights, and Leaflet interactive route mapping.",
    ),
    ModuleStatusItem(
        key="agent_orchestration",
        name="Multi-Agent Orchestrator & Travel Assistant",
        phase=5,
        status="implemented",
        description="6-agent registry, tool registry, task manager, audit logging, packing lists, and daily assistant.",
    ),
    ModuleStatusItem(
        key="disruption_monitoring",
        name="Disruption Monitoring & Alerts",
        phase=6,
        status="implemented",
        description="Synthetic flight status simulation, manual disruption entry, notice upload parsing, and affected item detection.",
    ),
    ModuleStatusItem(
        key="replanning_approvals",
        name="Itinerary Replanning, Versioning & Approvals",
        phase=7,
        status="implemented",
        description="Alternative itinerary generation, original vs. revised comparison, approval gate, and version preservation.",
    ),
]


@router.get("/health", response_model=HealthResponse)
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    settings = get_settings()
    db_connected = False
    dialect = db.bind.dialect.name if db.bind is not None else "unknown"
    try:
        db.execute(text("SELECT 1"))
        db_connected = True
    except Exception:
        db_connected = False

    return HealthResponse(
        status="ok" if db_connected else "degraded",
        app_name=settings.app_name,
        database_connected=db_connected,
        database_dialect=dialect,
        model_provider=settings.model_provider,
        timestamp=datetime.now(timezone.utc),
    )


@router.get("/system/status", response_model=SystemStatusResponse)
def system_status(db: Session = Depends(get_db)) -> SystemStatusResponse:
    settings = get_settings()
    bind = db.get_bind()
    inspector = inspect(bind)
    table_names = sorted(inspector.get_table_names())
    app_tables = [t for t in table_names if t != "alembic_version"]

    record_counts: Dict[str, int] = {
        "users": db.query(User).count(),
        "destinations": db.query(Destination).count(),
        "places": db.query(Place).count(),
        "activities": db.query(Activity).count(),
        "trips": db.query(Trip).count(),
    }

    return SystemStatusResponse(
        app_name=settings.app_name,
        phase_completed=7,
        database_dialect=bind.dialect.name,
        table_count=len(app_tables),
        table_names=app_tables,
        record_counts=record_counts,
        synthetic_dataset_ready=record_counts["destinations"] > 0 and record_counts["activities"] > 0,
        modules=MODULES_ROADMAP,
    )
