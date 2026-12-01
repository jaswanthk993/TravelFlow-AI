from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.db.seed_dubai import DUBAI_DESTINATION_ID, seed_synthetic_dubai_catalog
from app.models import (
    Destination,
    ItineraryDay,
    ItineraryVersion,
    TravellerPreference,
    Trip,
    User,
)
from app.providers.base import ModelCompletionRequest, get_model_provider

EXPECTED_TABLES = {
    "users",
    "traveller_preferences",
    "trips",
    "trip_members",
    "destinations",
    "places",
    "activities",
    "itinerary_days",
    "itinerary_items",
    "itinerary_versions",
    "budgets",
    "expenses",
    "travel_events",
    "disruption_cases",
    "recovery_options",
    "approvals",
    "notifications",
    "agent_runs",
    "agent_tasks",
    "audit_logs",
}


def test_alembic_creates_all_required_tables(migrated_sqlite_db: tuple[str, sessionmaker]) -> None:
    _, TestingSessionLocal = migrated_sqlite_db
    with TestingSessionLocal() as db:
        inspector = inspect(db.get_bind())
        tables = set(inspector.get_table_names()) - {"alembic_version"}
        assert EXPECTED_TABLES.issubset(tables)
        assert len(tables) == 20


def test_foreign_key_and_check_constraints_enforced(
    migrated_sqlite_db: tuple[str, sessionmaker]
) -> None:
    _, TestingSessionLocal = migrated_sqlite_db
    with TestingSessionLocal() as db:
        # Foreign key violation: preference referencing nonexistent user
        bad_pref = TravellerPreference(
            user_id="nonexistent-user",
            category="interest",
            key="tech",
            value_json={"enabled": True},
            source_type="explicit",
            confidence=1.0,
        )
        db.add(bad_pref)
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

        # Check constraint violation: invalid preference source_type
        user = User(email="demo@travelflow.local", full_name="Aarav Mehta", home_city="Bengaluru")
        db.add(user)
        db.flush()

        bad_source_pref = TravellerPreference(
            user_id=user.id,
            category="interest",
            key="tech",
            value_json={"enabled": True},
            source_type="guessed_silently",
            confidence=0.9,
        )
        db.add(bad_source_pref)
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()


def test_itinerary_version_preservation_and_timestamps(
    migrated_sqlite_db: tuple[str, sessionmaker]
) -> None:
    _, TestingSessionLocal = migrated_sqlite_db
    with TestingSessionLocal() as db:
        seed_synthetic_dubai_catalog(db)
        user = User(email="aarav@travelflow.local", full_name="Aarav Mehta", home_city="Bengaluru")
        db.add(user)
        db.flush()

        trip = Trip(
            user_id=user.id,
            destination_id=DUBAI_DESTINATION_ID,
            title="Dubai 5-Day Tech & City Escape",
            status="planned",
            start_date=date(2026, 12, 10),
            end_date=date(2026, 12, 14),
            duration_days=5,
            traveller_count=1,
            budget_limit_inr=Decimal("60000.00"),
            is_synthetic=True,
        )
        db.add(trip)
        db.flush()

        v1 = ItineraryVersion(
            trip_id=trip.id,
            version_number=1,
            status="approved",
            change_summary="Initial 5-day plan",
            created_by_agent="trip_planning_agent",
            total_estimated_cost_inr=Decimal("48500.00"),
        )
        db.add(v1)
        db.flush()

        v2 = ItineraryVersion(
            trip_id=trip.id,
            version_number=2,
            parent_version_id=v1.id,
            status="proposed",
            change_summary="Rebooked arrival recovery plan",
            created_by_agent="itinerary_replanning_agent",
            total_estimated_cost_inr=Decimal("51200.00"),
        )
        db.add(v2)
        db.flush()

        day1 = ItineraryDay(
            trip_id=trip.id,
            version_id=v1.id,
            day_number=1,
            date=date(2026, 12, 10),
            theme="Arrival & Future Tech",
        )
        db.add(day1)
        db.commit()

        assert trip.created_at is not None
        assert v2.parent_version_id == v1.id
        versions = db.query(ItineraryVersion).filter_by(trip_id=trip.id).all()
        assert len(versions) == 2


def test_synthetic_dubai_catalog_seed_is_idempotent(
    migrated_sqlite_db: tuple[str, sessionmaker]
) -> None:
    _, TestingSessionLocal = migrated_sqlite_db
    with TestingSessionLocal() as db:
        first = seed_synthetic_dubai_catalog(db)
        second = seed_synthetic_dubai_catalog(db)
        assert first["places_added"] >= 10
        assert first["activities_added"] >= 8
        assert second["places_added"] == 0
        assert second["activities_added"] == 0

        dest = db.get(Destination, DUBAI_DESTINATION_ID)
        assert dest is not None
        assert dest.is_synthetic is True


def test_health_and_system_status_endpoints(
    client: TestClient, migrated_sqlite_db: tuple[str, sessionmaker]
) -> None:
    _, TestingSessionLocal = migrated_sqlite_db
    with TestingSessionLocal() as db:
        seed_synthetic_dubai_catalog(db)

    health_resp = client.get("/api/v1/health")
    assert health_resp.status_code == 200
    health_data = health_resp.json()
    assert health_data["status"] == "ok"
    assert health_data["database_connected"] is True
    assert health_data["database_dialect"] == "sqlite"
    assert health_data["model_provider"] == "deterministic_local"

    status_resp = client.get("/api/v1/system/status")
    assert status_resp.status_code == 200
    status_data = status_resp.json()
    assert status_data["phase_completed"] >= 1
    assert status_data["table_count"] == 20
    assert status_data["synthetic_dataset_ready"] is True
    assert status_data["record_counts"]["places"] >= 10
    assert status_data["record_counts"]["activities"] >= 8


def test_model_provider_interface() -> None:
    provider = get_model_provider("deterministic_local")
    response = provider.generate(
        ModelCompletionRequest(
            task_name="phase1_sanity_check",
            structured_context={"destination": "Dubai"},
        )
    )
    assert response.is_deterministic is True
    assert response.provider_name == "deterministic_local"
    assert response.structured_output["destination"] == "Dubai"
