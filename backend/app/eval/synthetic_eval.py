"""Repeatable 10-step Dubai demonstration & synthetic evaluation runner."""

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Dict, List

from fastapi.testclient import TestClient

from app.main import create_app


@dataclass
class EvalStepResult:
    step: int
    name: str
    passed: bool
    detail: str


def run_synthetic_dubai_evaluation(client: TestClient | None = None) -> Dict[str, Any]:
    """Execute the complete 10-step synthetic Dubai evaluation scenario."""
    if client is None:
        app = create_app()
        with TestClient(app) as local_client:
            return run_synthetic_dubai_evaluation(local_client)

    results: List[EvalStepResult] = []

    # 1. Create traveller profile via onboarding
    onb_resp = client.post(
        "/api/v1/travellers/onboarding",
        json={
            "email": "eval.aarav@travelflow.local",
            "full_name": "Aarav Mehta (Eval)",
            "home_city": "Bengaluru",
            "preferred_currency": "INR",
            "interests": ["technology", "sightseeing", "food", "shopping"],
            "budget_limit_inr": 60000.0,
            "transport_mode": "metro_and_taxi",
            "travel_pace": "balanced",
            "travel_notes": "Prefer metro transit and indoor AC venues during midday heat.",
        },
    )
    assert onb_resp.status_code == 201
    user_id = onb_resp.json()["profile"]["id"]
    results.append(
        EvalStepResult(
            1,
            "Create traveller profile",
            onb_resp.json()["profile"]["explicit_preference_count"] == 7,
            f"user_id={user_id}",
        )
    )

    # 2. Generate 5-day Dubai itinerary
    start_dt = (date.today() + timedelta(days=14)).isoformat()
    trip_resp = client.post(
        "/api/v1/trips",
        json={
            "user_id": user_id,
            "destination_id": "dest-dubai-synthetic",
            "title": "Dubai 5-Day Evaluation Trip",
            "start_date": start_dt,
            "duration_days": 5,
            "traveller_count": 1,
            "budget_limit_inr": 60000.0,
        },
    )
    assert trip_resp.status_code == 201
    detail = trip_resp.json()["detail"]
    trip_id = detail["trip"]["id"]
    v1_id = detail["active_version"]["id"]
    results.append(
        EvalStepResult(
            2,
            "Generate 5-day itinerary",
            len(detail["days"]) == 5 and detail["conflicts"] == [],
            f"trip_id={trip_id}, cost={detail['trip']['total_estimated_cost_inr']}",
        )
    )

    # 3. Verify activities on interactive map
    map_resp = client.get(f"/api/v1/trips/{trip_id}/map")
    assert map_resp.status_code == 200
    map_data = map_resp.json()
    results.append(
        EvalStepResult(
            3,
            "Show activities on interactive map",
            len(map_data["markers"]) >= 8 and len(map_data["day_routes"]) == 5,
            f"markers={len(map_data['markers'])}, distance_km={map_data['total_distance_km']}",
        )
    )

    # 4. Calculate estimated expenses
    budget_resp = client.post(f"/api/v1/trips/{trip_id}/budget/analyze")
    assert budget_resp.status_code == 200
    overview = budget_resp.json()["overview"]
    results.append(
        EvalStepResult(
            4,
            "Calculate estimated expenses",
            0 < overview["estimated_total_inr"] <= 60000.0,
            f"estimated_inr={overview['estimated_total_inr']}",
        )
    )

    # 5. Simulate flight cancellation
    sim_resp = client.post(
        f"/api/v1/trips/{trip_id}/disruptions/simulate",
        json={
            "flight_ref": "SYN-EK501",
            "status": "cancelled",
            "delay_minutes": 360,
            "reason": "Synthetic crew rotation cancellation",
        },
    )
    assert sim_resp.status_code == 201
    case = sim_resp.json()["disruption_case"]
    results.append(
        EvalStepResult(
            5,
            "Simulate flight cancellation (synthetic labelled)",
            case["travel_event"]["is_synthetic"] is True
            and case["travel_event"]["source_kind"] == "synthetic",
            f"case_id={case['id']}",
        )
    )

    # 6. Identify affected activities
    results.append(
        EvalStepResult(
            6,
            "Identify affected activities",
            len(case["affected_items"]) >= 2,
            f"affected_count={len(case['affected_items'])}",
        )
    )

    # 7. Generate alternative itineraries
    replan_resp = client.post(
        f"/api/v1/trips/{trip_id}/replan",
        json={"disruption_case_id": case["id"]},
    )
    assert replan_resp.status_code == 201
    options = replan_resp.json()["options"]
    results.append(
        EvalStepResult(
            7,
            "Generate alternative itineraries",
            len(options) >= 2 and replan_resp.json()["agent_response"]["requires_approval"] is True,
            f"options={len(options)}",
        )
    )

    # 8. Compare original and revised itinerary
    opt_a = options[0]
    diff = opt_a["comparison_diff_json"]
    results.append(
        EvalStepResult(
            8,
            "Compare original vs revised itinerary",
            diff["original_version_number"] == 1
            and diff["proposed_version_number"] >= 2
            and len(diff["changes"]) >= 2,
            f"cost_delta={diff['cost_delta_inr']}",
        )
    )

    # 9. Ask traveller to approve & execute approval
    approve_resp = client.post(
        f"/api/v1/approvals/{opt_a['approval_id']}/decide",
        json={"decision": "approved", "decision_note": "Eval approval of synthetic rebook"},
    )
    assert approve_resp.status_code == 200
    results.append(
        EvalStepResult(
            9,
            "Approve revised itinerary",
            approve_resp.json()["status"] == "approved",
            f"approval_id={opt_a['approval_id']}",
        )
    )

    # 10. Save approved version & audit history while preserving v1
    final_detail = client.get(f"/api/v1/trips/{trip_id}").json()
    v1_preserved = client.get(f"/api/v1/trips/{trip_id}?version_id={v1_id}").json()
    audits = client.get(f"/api/v1/audit-logs?trip_id={trip_id}").json()
    results.append(
        EvalStepResult(
            10,
            "Save approved version & audit history",
            final_detail["trip"]["active_version_id"] == opt_a["proposed_version_id"]
            and v1_preserved["active_version"]["status"] == "superseded"
            and len(audits) >= 6,
            f"active_ver=v{final_detail['active_version']['version_number']}, audit_count={len(audits)}",
        )
    )

    all_passed = all(r.passed for r in results)
    return {
        "passed": all_passed,
        "total_steps": len(results),
        "passed_steps": sum(1 for r in results if r.passed),
        "steps": [r.__dict__ for r in results],
    }


def main() -> None:
    report = run_synthetic_dubai_evaluation()
    for step in report["steps"]:
        mark = "PASS" if step["passed"] else "FAIL"
        print(f"[{mark}] Step {step['step']}: {step['name']} ({step['detail']})")
    print(f"Summary: {report['passed_steps']}/{report['total_steps']} steps passed.")
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
