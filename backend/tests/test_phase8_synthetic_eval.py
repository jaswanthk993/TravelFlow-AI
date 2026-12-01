from fastapi.testclient import TestClient

from app.eval.synthetic_eval import run_synthetic_dubai_evaluation


def test_complete_ten_step_dubai_synthetic_evaluation(client: TestClient) -> None:
    report = run_synthetic_dubai_evaluation(client)
    assert report["passed"] is True
    assert report["passed_steps"] == 10
    assert report["total_steps"] == 10


def test_invalid_and_missing_travel_data_edge_cases(client: TestClient) -> None:
    # Missing trip endpoints return 404 cleanly
    assert client.get("/api/v1/trips/missing-id").status_code == 404
    assert client.get("/api/v1/trips/missing-id/budget").status_code == 404
    assert client.get("/api/v1/trips/missing-id/map").status_code == 404
    assert client.get("/api/v1/trips/missing-id/assistant").status_code == 404

    # Create demo trip and verify invalid item time range (end <= start) rejected
    demo_resp = client.post("/api/v1/trips/demo-dubai")
    trip_id = demo_resp.json()["detail"]["trip"]["id"]
    first_item_id = demo_resp.json()["detail"]["days"][0]["items"][0]["id"]

    bad_time = client.patch(
        f"/api/v1/trips/{trip_id}/items/{first_item_id}",
        json={"start_time": "16:00", "end_time": "15:00"},
    )
    assert bad_time.status_code == 422

    # Corrupt non-UTF-8 notice upload rejected cleanly
    bad_upload = client.post(
        f"/api/v1/trips/{trip_id}/disruptions/upload",
        files={"file": ("corrupt.txt", b"\xff\xfe\x00\x01", "text/plain")},
    )
    assert bad_upload.status_code == 400

    # Replanning against nonexistent disruption case returns 404
    bad_replan = client.post(
        f"/api/v1/trips/{trip_id}/replan",
        json={"disruption_case_id": "nonexistent-case"},
    )
    assert bad_replan.status_code == 404
