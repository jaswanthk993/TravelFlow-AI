from fastapi.testclient import TestClient


def test_budget_estimation_actual_tracking_overrun_and_cost_savings(client: TestClient) -> None:
    demo_resp = client.post("/api/v1/trips/demo-dubai")
    assert demo_resp.status_code == 201
    trip_id = demo_resp.json()["detail"]["trip"]["id"]

    budget_resp = client.get(f"/api/v1/trips/{trip_id}/budget")
    assert budget_resp.status_code == 200
    overview = budget_resp.json()
    assert overview["total_budget_inr"] == 60000.0
    assert overview["estimated_total_inr"] > 0
    assert overview["estimated_total_inr"] <= 60000.0
    assert overview["actual_spent_inr"] == 0.0
    assert overview["is_over_budget"] is False
    assert len(overview["expenses"]) >= 5

    # Record an actual expense that stays within budget
    exp1 = client.post(
        f"/api/v1/trips/{trip_id}/expenses",
        json={
            "category": "transport",
            "description": "Dubai Metro Nol Card",
            "amount_inr": 1500.0,
            "expense_type": "actual",
        },
    )
    assert exp1.status_code == 201
    exp1_id = exp1.json()["id"]

    # Record an excessive shopping expense triggering budget overrun
    exp2 = client.post(
        f"/api/v1/trips/{trip_id}/expenses",
        json={
            "category": "shopping",
            "description": "Luxury Electronics Purchase",
            "amount_inr": 62000.0,
            "expense_type": "actual",
        },
    )
    assert exp2.status_code == 201

    analyze_resp = client.post(f"/api/v1/trips/{trip_id}/budget/analyze")
    assert analyze_resp.status_code == 200
    data = analyze_resp.json()
    assert data["agent_response"]["agent_name"] == "budget_management_agent"
    assert data["overview"]["actual_spent_inr"] == 63500.0
    assert data["overview"]["remaining_actual_inr"] == -3500.0
    assert data["overview"]["is_over_budget"] is True
    assert len(data["overview"]["suggestions"]) >= 1
    assert any("overrun" in w.lower() for w in data["agent_response"]["warnings"])

    # Delete the small expense and verify recalculation
    del_resp = client.delete(f"/api/v1/trips/{trip_id}/expenses/{exp1_id}")
    assert del_resp.status_code == 204
    after = client.get(f"/api/v1/trips/{trip_id}/budget").json()
    assert after["actual_spent_inr"] == 62000.0


def test_trip_map_endpoint_returns_coordinates_and_day_routes(client: TestClient) -> None:
    demo_resp = client.post("/api/v1/trips/demo-dubai")
    assert demo_resp.status_code == 201
    trip_id = demo_resp.json()["detail"]["trip"]["id"]

    map_resp = client.get(f"/api/v1/trips/{trip_id}/map")
    assert map_resp.status_code == 200
    map_data = map_resp.json()

    assert map_data["destination_name"] == "Dubai"
    assert len(map_data["day_routes"]) == 5
    assert len(map_data["markers"]) >= 8
    assert map_data["total_distance_km"] > 0

    for marker in map_data["markers"]:
        assert 24.5 <= marker["latitude"] <= 25.8
        assert 54.8 <= marker["longitude"] <= 55.8
        assert marker["is_synthetic"] is True
