from fastapi.testclient import TestClient


def test_replanning_generates_alternatives_and_requires_approval(client: TestClient) -> None:
    demo_resp = client.post("/api/v1/trips/demo-dubai")
    trip = demo_resp.json()["detail"]["trip"]
    trip_id = trip["id"]
    orig_v1_id = trip["active_version_id"]

    # Simulate flight cancellation
    sim_resp = client.post(
        f"/api/v1/trips/{trip_id}/disruptions/simulate",
        json={"flight_ref": "SYN-EK501", "status": "cancelled", "delay_minutes": 360},
    )
    case_id = sim_resp.json()["disruption_case"]["id"]

    # Generate recovery options
    replan_resp = client.post(
        f"/api/v1/trips/{trip_id}/replan",
        json={"disruption_case_id": case_id},
    )
    assert replan_resp.status_code == 201
    replan_data = replan_resp.json()
    assert replan_data["agent_response"]["agent_name"] == "itinerary_replanning_agent"
    assert replan_data["agent_response"]["status"] == "awaiting_approval"
    assert replan_data["agent_response"]["requires_approval"] is True
    assert len(replan_data["options"]) == 2

    # Master itinerary must NOT be updated before traveller approval!
    detail_before = client.get(f"/api/v1/trips/{trip_id}").json()
    assert detail_before["trip"]["active_version_id"] == orig_v1_id
    assert len(detail_before["versions"]) == 3  # v1 (approved) + v2, v3 (proposed)

    # Approve the first (recommended) option
    opt1 = replan_data["options"][0]
    assert opt1["comparison_diff_json"]["original_version_number"] == 1
    assert opt1["comparison_diff_json"]["proposed_version_number"] == 2
    assert len(opt1["comparison_diff_json"]["changes"]) >= 2

    approve_resp = client.post(
        f"/api/v1/approvals/{opt1['approval_id']}/decide",
        json={"decision": "approved", "decision_note": "Looks good, keep Museum of the Future."},
    )
    assert approve_resp.status_code == 200
    assert approve_resp.json()["status"] == "approved"

    # Active version is now v2, v1 is superseded & preserved, trip is planned again
    detail_after = client.get(f"/api/v1/trips/{trip_id}").json()
    assert detail_after["trip"]["active_version_id"] == opt1["proposed_version_id"]
    assert detail_after["trip"]["status"] == "planned"
    v1_after = client.get(f"/api/v1/trips/{trip_id}?version_id={orig_v1_id}").json()
    assert v1_after["active_version"]["status"] == "superseded"
    assert len(v1_after["days"]) == 5

    # Re-deciding an already approved request yields 409
    repeat_resp = client.post(
        f"/api/v1/approvals/{opt1['approval_id']}/decide",
        json={"decision": "rejected"},
    )
    assert repeat_resp.status_code == 409


def test_rejecting_replan_keeps_original_itinerary_untouched(client: TestClient) -> None:
    demo_resp = client.post("/api/v1/trips/demo-dubai")
    trip = demo_resp.json()["detail"]["trip"]
    trip_id = trip["id"]
    orig_v1_id = trip["active_version_id"]

    sim_resp = client.post(
        f"/api/v1/trips/{trip_id}/disruptions/simulate",
        json={"flight_ref": "SYN-EK501", "status": "cancelled", "delay_minutes": 360},
    )
    case_id = sim_resp.json()["disruption_case"]["id"]

    replan_resp = client.post(
        f"/api/v1/trips/{trip_id}/replan",
        json={"disruption_case_id": case_id},
    )
    for opt in replan_resp.json()["options"]:
        rej = client.post(
            f"/api/v1/approvals/{opt['approval_id']}/decide",
            json={"decision": "rejected", "decision_note": "Will arrange alternate manually"},
        )
        assert rej.status_code == 200
        assert rej.json()["status"] == "rejected"

    detail_after = client.get(f"/api/v1/trips/{trip_id}").json()
    assert detail_after["trip"]["active_version_id"] == orig_v1_id
    assert detail_after["active_version"]["version_number"] == 1
    assert detail_after["active_version"]["status"] == "approved"
