from fastapi.testclient import TestClient


def test_simulate_flight_cancellation_and_identify_affected_activities(client: TestClient) -> None:
    demo_resp = client.post("/api/v1/trips/demo-dubai")
    assert demo_resp.status_code == 201
    trip = demo_resp.json()["detail"]["trip"]
    trip_id = trip["id"]
    orig_ver_id = trip["active_version_id"]

    sim_resp = client.post(
        f"/api/v1/trips/{trip_id}/disruptions/simulate",
        json={
            "flight_ref": "SYN-EK501",
            "status": "cancelled",
            "delay_minutes": 360,
            "reason": "Synthetic operational cancellation of morning arrival flight",
        },
    )
    assert sim_resp.status_code == 201
    data = sim_resp.json()
    case = data["disruption_case"]
    agent_resp = data["agent_response"]

    assert agent_resp["agent_name"] == "disruption_monitoring_agent"
    assert agent_resp["status"] == "success"
    assert case["travel_event"]["source_kind"] == "synthetic"
    assert case["travel_event"]["is_synthetic"] is True
    assert len(case["affected_items"]) >= 2
    assert any("SYN-EK501" in item["title"] for item in case["affected_items"])

    # Original confirmed itinerary version must remain untouched
    detail_after = client.get(f"/api/v1/trips/{trip_id}").json()
    assert detail_after["trip"]["active_version_id"] == orig_ver_id

    # Notification should be created
    notes_resp = client.get(f"/api/v1/notifications?user_id={trip['user_id']}&unread_only=true")
    assert notes_resp.status_code == 200
    notes = notes_resp.json()
    assert len(notes) >= 1
    assert notes[0]["category"] == "disruption"

    mark_resp = client.patch(f"/api/v1/notifications/{notes[0]['id']}/read")
    assert mark_resp.status_code == 200
    assert mark_resp.json()["is_read"] is True


def test_manual_disruption_and_uploaded_notice_distinguish_sources(client: TestClient) -> None:
    demo_resp = client.post("/api/v1/trips/demo-dubai")
    trip_id = demo_resp.json()["detail"]["trip"]["id"]

    # Manual disruption
    man_resp = client.post(
        f"/api/v1/trips/{trip_id}/disruptions/manual",
        json={
            "event_type": "venue_closure",
            "title": "Museum of the Future Maintenance Window",
            "description": "Closed on Day 1 afternoon for private summit.",
            "status": "cancelled",
            "day_number": 1,
            "severity": "high",
        },
    )
    assert man_resp.status_code == 201
    man_case = man_resp.json()["disruption_case"]
    assert man_case["travel_event"]["source_kind"] == "manual_input"
    assert man_case["travel_event"]["is_synthetic"] is False

    # Uploaded cancellation notice (.txt)
    notice_text = (
        "URGENT AIRLINE NOTICE: Flight SYN-EK502 on Day 5 has been cancelled due to schedule adjustment."
    )
    up_resp = client.post(
        f"/api/v1/trips/{trip_id}/disruptions/upload",
        files={"file": ("airline_notice.txt", notice_text.encode("utf-8"), "text/plain")},
    )
    assert up_resp.status_code == 201
    up_case = up_resp.json()["disruption_case"]
    assert up_case["travel_event"]["source_kind"] == "uploaded_document"
    assert up_case["travel_event"]["provider_ref"] == "SYN-EK502"
    assert up_case["travel_event"]["is_synthetic"] is False
    assert any(item["day_number"] == 5 for item in up_case["affected_items"])

    # Empty upload rejected cleanly
    bad_up = client.post(
        f"/api/v1/trips/{trip_id}/disruptions/upload",
        files={"file": ("empty.txt", b"", "text/plain")},
    )
    assert bad_up.status_code == 400
