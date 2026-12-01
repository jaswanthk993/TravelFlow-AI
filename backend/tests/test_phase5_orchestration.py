from fastapi.testclient import TestClient


def test_orchestrator_registry_lists_six_agents_and_tools(client: TestClient) -> None:
    resp = client.get("/api/v1/orchestrator/registry")
    assert resp.status_code == 200
    data = resp.json()
    agent_names = {a["name"] for a in data["agents"]}
    assert agent_names == {
        "personal_preference_agent",
        "trip_planning_agent",
        "budget_management_agent",
        "disruption_monitoring_agent",
        "itinerary_replanning_agent",
        "personal_travel_assistant_agent",
    }
    assert len(data["tools"]) >= 10


def test_central_orchestrator_runs_multi_agent_workflow_and_logs_audit(client: TestClient) -> None:
    demo_resp = client.post("/api/v1/trips/demo-dubai")
    assert demo_resp.status_code == 201
    trip = demo_resp.json()["detail"]["trip"]

    run_resp = client.post(
        "/api/v1/orchestrator/runs",
        json={
            "trigger_type": "budget_review",
            "user_request": "Review my Dubai budget and prepare my packing checklist.",
            "trip_id": trip["id"],
            "user_id": trip["user_id"],
        },
    )
    assert run_resp.status_code == 201
    run_data = run_resp.json()
    assert run_data["status"] == "completed"
    assert len(run_data["tasks"]) == 2
    assert [t["agent_name"] for t in run_data["tasks"]] == [
        "budget_management_agent",
        "personal_travel_assistant_agent",
    ]
    assert all(t["status"] == "completed" for t in run_data["tasks"])
    assert all(len(t["evidence_json"]) >= 1 for t in run_data["tasks"])

    # Verify audit logs recorded orchestrator start & finish + agent actions
    audits_resp = client.get(f"/api/v1/audit-logs?trip_id={trip['id']}")
    assert audits_resp.status_code == 200
    actions = {a["action"] for a in audits_resp.json()}
    assert "start_agent_run" in actions
    assert "finish_agent_run" in actions
    assert "analyze_budget" in actions
    assert "generate_travel_briefing" in actions


def test_orchestrator_handles_missing_context_gracefully(client: TestClient) -> None:
    bad_run = client.post(
        "/api/v1/orchestrator/runs",
        json={
            "trigger_type": "budget_review",
            "user_request": "Review budget for nonexistent trip",
            "trip_id": "nonexistent-trip-id",
        },
    )
    assert bad_run.status_code == 201
    run_data = bad_run.json()
    assert run_data["status"] == "failed"
    assert "failed" in run_data["final_summary"].lower()
    assert any(t["status"] == "failed" and t["error_message"] for t in run_data["tasks"])


def test_personal_travel_assistant_briefing(client: TestClient) -> None:
    demo_resp = client.post("/api/v1/trips/demo-dubai")
    trip_id = demo_resp.json()["detail"]["trip"]["id"]

    brief_resp = client.get(f"/api/v1/trips/{trip_id}/assistant")
    assert brief_resp.status_code == 200
    brief = brief_resp.json()
    assert brief["destination"] == "Dubai"
    assert len(brief["daily_schedules"]) == 5
    assert len(brief["packing_list"]) == 3
    assert len(brief["checklist"]) >= 4
    assert len(brief["reminders"]) >= 2
    assert brief["agent_response"]["agent_name"] == "personal_travel_assistant_agent"
