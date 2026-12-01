from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.models import AuditLog, TravellerPreference


def test_traveller_onboarding_and_explicit_vs_inferred_preferences(
    client: TestClient, migrated_sqlite_db: tuple[str, sessionmaker]
) -> None:
    _, TestingSessionLocal = migrated_sqlite_db

    onboarding_payload = {
        "email": "aarav.test@travelflow.local",
        "full_name": "Aarav Mehta",
        "home_city": "Bengaluru",
        "preferred_currency": "INR",
        "interests": ["technology", "sightseeing", "food", "shopping"],
        "budget_limit_inr": 60000.0,
        "transport_mode": "metro_and_taxi",
        "travel_pace": "balanced",
        "travel_notes": "Prefer indoor AC attractions at noon and metro transit.",
    }

    resp = client.post("/api/v1/travellers/onboarding", json=onboarding_payload)
    assert resp.status_code == 201
    data = resp.json()

    profile = data["profile"]
    agent_resp = data["agent_response"]
    assert profile["full_name"] == "Aarav Mehta"
    assert profile["explicit_preference_count"] == 7  # 4 interests + budget + transport + pace
    assert profile["inferred_preference_count"] >= 2  # indoor + metro
    assert agent_resp["agent_name"] == "personal_preference_agent"
    assert agent_resp["status"] == "success"
    assert agent_resp["requires_approval"] is False

    user_id = profile["id"]

    # Verify explicit vs inferred filtering
    explicit_resp = client.get(f"/api/v1/travellers/{user_id}/preferences?source_type=explicit")
    assert explicit_resp.status_code == 200
    explicit_items = explicit_resp.json()
    assert len(explicit_items) == 7
    assert all(item["source_type"] == "explicit" for item in explicit_items)
    assert all(item["confidence"] == 1.0 for item in explicit_items)

    inferred_resp = client.get(f"/api/v1/travellers/{user_id}/preferences?source_type=inferred")
    assert inferred_resp.status_code == 200
    inferred_items = inferred_resp.json()
    assert len(inferred_items) >= 2
    assert all(item["source_type"] == "inferred" for item in inferred_items)
    assert all(item["confidence"] < 1.0 for item in inferred_items)
    assert all(item["evidence_text"] for item in inferred_items)

    # Verify audit logs captured onboarding writes
    with TestingSessionLocal() as db:
        audits = db.query(AuditLog).filter(AuditLog.user_id == user_id).all()
        assert len(audits) >= 8


def test_preference_crud_and_explicit_preservation_on_inference(client: TestClient) -> None:
    # Load demo profile
    demo_resp = client.post("/api/v1/travellers/demo-profile")
    assert demo_resp.status_code == 200
    user_id = demo_resp.json()["profile"]["id"]

    # Update traveller profile
    patch_profile = client.patch(
        f"/api/v1/travellers/{user_id}",
        json={"home_city": "Mumbai", "preferred_currency": "INR"},
    )
    assert patch_profile.status_code == 200
    assert patch_profile.json()["home_city"] == "Mumbai"

    # Add explicit preference manually
    add_pref = client.post(
        f"/api/v1/travellers/{user_id}/preferences",
        json={
            "category": "dietary",
            "key": "vegetarian",
            "value_json": {"label": "Vegetarian friendly restaurants"},
            "source_type": "explicit",
            "confidence": 1.0,
            "evidence_text": "Added by user",
        },
    )
    assert add_pref.status_code == 201
    pref_id = add_pref.json()["id"]

    # Duplicate explicit preference without upsert=true yields 409
    dup_pref = client.post(
        f"/api/v1/travellers/{user_id}/preferences",
        json={
            "category": "dietary",
            "key": "vegetarian",
            "value_json": {"label": "Duplicate"},
            "source_type": "explicit",
            "confidence": 1.0,
        },
    )
    assert dup_pref.status_code == 409

    # Running inference with 'technology' note must NOT overwrite explicit technology preference
    infer_resp = client.post(
        f"/api/v1/travellers/{user_id}/preferences/infer",
        json={"notes": "I love technology and affordable street food."},
    )
    assert infer_resp.status_code == 200
    infer_data = infer_resp.json()
    assert any("Preserved explicit user preferences" in w for w in infer_data["warnings"])

    # Edit preference
    edit_resp = client.patch(
        f"/api/v1/travellers/{user_id}/preferences/{pref_id}",
        json={"value_json": {"label": "Strict Vegetarian Only"}},
    )
    assert edit_resp.status_code == 200
    assert edit_resp.json()["value_json"]["label"] == "Strict Vegetarian Only"

    # Delete preference
    del_resp = client.delete(f"/api/v1/travellers/{user_id}/preferences/{pref_id}")
    assert del_resp.status_code == 204

    prefs_after = client.get(f"/api/v1/travellers/{user_id}/preferences").json()
    assert all(item["id"] != pref_id for item in prefs_after)


def test_invalid_traveller_and_preference_inputs_rejected(client: TestClient) -> None:
    bad_profile = client.post(
        "/api/v1/travellers",
        json={"email": "not-an-email", "full_name": "Test User"},
    )
    assert bad_profile.status_code == 422

    missing_profile = client.get("/api/v1/travellers/does-not-exist/preferences")
    assert missing_profile.status_code == 404
