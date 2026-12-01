from datetime import date
from fastapi.testclient import TestClient

from app.planning.scheduler import detect_schedule_conflicts


def test_demo_dubai_five_day_itinerary_generation_within_budget(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/trips/demo-dubai",
        json={"start_date": "2026-12-10"},
    )
    assert resp.status_code == 201
    payload = resp.json()
    detail = payload["detail"]
    agent_resp = payload["agent_response"]

    assert agent_resp["agent_name"] == "trip_planning_agent"
    assert agent_resp["status"] == "success"
    assert detail["trip"]["duration_days"] == 5
    assert detail["trip"]["traveller_count"] == 1
    assert detail["trip"]["budget_limit_inr"] == 60000.0
    assert detail["trip"]["total_estimated_cost_inr"] <= 60000.0
    assert detail["trip"]["is_synthetic"] is True

    # Five days created with zero conflicts and non-empty items
    assert len(detail["days"]) == 5
    assert detail["conflicts"] == []
    total_items = sum(len(d["items"]) for d in detail["days"])
    assert total_items >= 8

    # Synthetic flight anchors exist and are never marked as real bookings
    flight_items = [
        item
        for d in detail["days"]
        for item in d["items"]
        if item["item_type"] == "flight"
    ]
    assert len(flight_items) == 2
    assert all(f["is_synthetic"] is True for f in flight_items)
    assert all(f["booking_status"] == "unbooked_plan" for f in flight_items)

    # Every scheduled activity carries a rationale
    activity_items = [
        item
        for d in detail["days"]
        for item in d["items"]
        if item["item_type"] in ("activity", "meal")
    ]
    assert len(activity_items) >= 4
    assert all(bool(a["rationale"]) for a in activity_items)
    assert detail["route_metrics"]["total_distance_km"] > 0


def test_itinerary_version_preservation_on_regeneration(client: TestClient) -> None:
    demo_resp = client.post("/api/v1/trips/demo-dubai")
    assert demo_resp.status_code == 201
    trip_id = demo_resp.json()["detail"]["trip"]["id"]
    v1_id = demo_resp.json()["detail"]["active_version"]["id"]

    regen_resp = client.post(f"/api/v1/trips/{trip_id}/generate")
    assert regen_resp.status_code == 200
    regen_detail = regen_resp.json()["detail"]

    assert regen_detail["active_version"]["version_number"] == 2
    assert len(regen_detail["versions"]) == 2
    assert {v["version_number"] for v in regen_detail["versions"]} == {1, 2}

    # Fetch original v1 explicitly and verify it is preserved intact
    v1_resp = client.get(f"/api/v1/trips/{trip_id}?version_id={v1_id}")
    assert v1_resp.status_code == 200
    assert v1_resp.json()["active_version"]["version_number"] == 1
    assert v1_resp.json()["active_version"]["status"] == "superseded"


def test_schedule_conflict_detection_for_overlap_hours_and_budget(client: TestClient) -> None:
    # Unit test detector directly for opening hours & overlap & budget
    conflicts = detect_schedule_conflicts(
        items_with_meta=[
            {
                "id": "i1",
                "day_number": 1,
                "title": "Museum of the Future",
                "start_time": "07:00",
                "end_time": "09:00",
                "sort_order": 0,
                "travel_time_minutes": 0,
                "estimated_cost_inr": 3500.0,
                "status": "scheduled",
                "open_time": "09:30",
                "close_time": "21:00",
            },
            {
                "id": "i2",
                "day_number": 1,
                "title": "Overlapping Stop",
                "start_time": "08:30",
                "end_time": "10:00",
                "sort_order": 1,
                "travel_time_minutes": 20,
                "estimated_cost_inr": 3000.0,
                "status": "scheduled",
                "open_time": None,
                "close_time": None,
            },
        ],
        budget_limit_inr=5000.0,
    )
    types = {c.conflict_type for c in conflicts}
    assert "outside_opening_hours" in types
    assert "time_overlap" in types
    assert "budget_overrun" in types

    # Integration test via API: add an overlapping item to Day 1
    demo_resp = client.post("/api/v1/trips/demo-dubai")
    trip_id = demo_resp.json()["detail"]["trip"]["id"]

    add_resp = client.post(
        f"/api/v1/trips/{trip_id}/items",
        json={
            "day_number": 1,
            "title": "Conflicting Morning Briefing",
            "item_type": "activity",
            "start_time": "08:45",
            "end_time": "09:30",
            "estimated_cost_inr": 500.0,
            "travel_time_minutes": 10,
        },
    )
    assert add_resp.status_code == 201
    conflicts_api = add_resp.json()["conflicts"]
    assert any(c["conflict_type"] == "time_overlap" for c in conflicts_api)


def test_invalid_trip_inputs_rejected(client: TestClient) -> None:
    bad_user = client.post(
        "/api/v1/trips",
        json={
            "user_id": "missing-user",
            "destination_id": "dest-dubai-synthetic",
            "title": "Invalid Trip",
            "start_date": date.today().isoformat(),
            "duration_days": 5,
            "traveller_count": 1,
            "budget_limit_inr": 60000,
        },
    )
    assert bad_user.status_code == 404

    bad_days = client.post(
        "/api/v1/trips",
        json={
            "user_id": "any",
            "destination_id": "dest-dubai-synthetic",
            "title": "Too Long",
            "start_date": date.today().isoformat(),
            "duration_days": 30,
            "traveller_count": 1,
            "budget_limit_inr": 60000,
        },
    )
    assert bad_days.status_code == 422
