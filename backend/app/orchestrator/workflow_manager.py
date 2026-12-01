"""Central Orchestrator and Workflow Manager coordinating TravelFlow AI agents."""

from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.agents.assistant_agent import PersonalTravelAssistantAgent
from app.agents.budget_agent import BudgetManagementAgent
from app.agents.planning_agent import TripPlanningAgent
from app.agents.preference_agent import PersonalPreferenceAgent
from app.models import AgentRun, Trip, User
from app.orchestrator.approval_manager import ApprovalManager
from app.orchestrator.registry import build_default_registries
from app.orchestrator.task_manager import TaskManager
from app.schemas.agent import AgentResponse


class CentralOrchestrator:
    """Identifies required agents, assigns ordered tasks, passes context, and logs runs."""

    def __init__(self, db: Session):
        self.db = db
        self.agent_registry, self.tool_registry = build_default_registries()
        self.tasks = TaskManager(db)
        self.approvals = ApprovalManager(db)

    def plan_workflow(self, trigger_type: str, user_request: str) -> List[str]:
        """Determine the sequence of specialised agents needed for the request."""
        if trigger_type == "plan_and_budget":
            return [
                "personal_preference_agent",
                "trip_planning_agent",
                "budget_management_agent",
                "personal_travel_assistant_agent",
            ]
        if trigger_type == "budget_review":
            return ["budget_management_agent", "personal_travel_assistant_agent"]
        if trigger_type == "assistant_briefing":
            return ["personal_travel_assistant_agent"]

        lowered = user_request.lower()
        selected: List[str] = []
        if any(k in lowered for k in ("prefer", "interest", "note", "profile")):
            selected.append("personal_preference_agent")
        if any(k in lowered for k in ("plan", "itinerary", "schedule", "trip", "dubai")):
            selected.append("trip_planning_agent")
        if any(k in lowered for k in ("budget", "cost", "expense", "spend", "save")):
            selected.append("budget_management_agent")
        if any(k in lowered for k in ("pack", "checklist", "remind", "summary", "brief")):
            selected.append("personal_travel_assistant_agent")

        if not selected:
            selected = [
                "personal_preference_agent",
                "budget_management_agent",
                "personal_travel_assistant_agent",
            ]
        return selected

    def execute_run(
        self,
        *,
        trigger_type: str,
        user_request: str,
        trip_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> AgentRun:
        trip = self.db.get(Trip, trip_id) if trip_id else None
        resolved_user_id = user_id or (trip.user_id if trip else None)
        user = self.db.get(User, resolved_user_id) if resolved_user_id else None

        workflow_agents = self.plan_workflow(trigger_type, user_request)
        run = self.tasks.start_run(
            trigger_type=trigger_type,
            user_request=user_request,
            trip_id=trip.id if trip else None,
            user_id=user.id if user else None,
            plan={"agents": workflow_agents},
        )

        shared_context: Dict[str, Any] = {
            "trip_id": trip.id if trip else None,
            "user_id": user.id if user else None,
            "request": user_request,
        }
        requires_any_approval = False
        completed_summaries: List[str] = []

        try:
            for idx, agent_name in enumerate(workflow_agents, start=1):
                task = self.tasks.create_task(
                    agent_run=run,
                    agent_name=agent_name,
                    task_name=f"execute_{agent_name}",
                    sequence_order=idx,
                    input_payload=dict(shared_context),
                )

                response = self._dispatch_agent(
                    agent_name=agent_name,
                    user_request=user_request,
                    trip=trip,
                    user=user,
                )
                self.tasks.complete_task(task, response)
                shared_context[agent_name] = response.result
                if response.requires_approval:
                    requires_any_approval = True
                completed_summaries.append(f"{agent_name}: {response.status}")

            final_status = "awaiting_approval" if requires_any_approval else "completed"
            self.tasks.finish_run(
                run,
                status=final_status,
                final_summary=" | ".join(completed_summaries),
            )
            self.db.commit()
        except Exception as exc:
            # Record failure cleanly on the run without swallowing the error trace
            for t in run.tasks:
                if t.status == "running":
                    self.tasks.fail_task(t, str(exc))
            self.tasks.finish_run(
                run,
                status="failed",
                final_summary=f"Orchestration failed: {exc}",
            )
            self.db.commit()

        self.db.refresh(run)
        return run

    def _dispatch_agent(
        self,
        *,
        agent_name: str,
        user_request: str,
        trip: Optional[Trip],
        user: Optional[User],
    ) -> AgentResponse:
        if agent_name == "personal_preference_agent":
            if user is None:
                raise ValueError("PersonalPreferenceAgent requires a valid traveller user_id.")
            agent = PersonalPreferenceAgent(self.db)
            return agent.infer_from_notes(user.id, user_request, commit=False)

        if agent_name == "trip_planning_agent":
            if trip is None:
                raise ValueError("TripPlanningAgent requires a valid trip_id.")
            agent = TripPlanningAgent(self.db)
            _, resp = agent.generate_itinerary(trip, change_summary="Orchestrator-triggered itinerary plan")
            return resp

        if agent_name == "budget_management_agent":
            if trip is None:
                raise ValueError("BudgetManagementAgent requires a valid trip_id.")
            agent = BudgetManagementAgent(self.db)
            _, resp = agent.analyze(trip)
            return resp

        if agent_name == "personal_travel_assistant_agent":
            if trip is None:
                raise ValueError("PersonalTravelAssistantAgent requires a valid trip_id.")
            agent = PersonalTravelAssistantAgent(self.db)
            _, resp = agent.generate_briefing(trip)
            return resp

        raise ValueError(f"Unsupported orchestrator agent '{agent_name}'.")
