"""Custom Task Manager tracking AgentRun and AgentTask execution lifecycles."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models import AgentRun, AgentTask, AuditLog
from app.schemas.agent import AgentResponse


class TaskManager:
    """Persists orchestrator runs, per-agent tasks, evidence, warnings, and errors."""

    def __init__(self, db: Session):
        self.db = db

    def start_run(
        self,
        *,
        trigger_type: str,
        user_request: str,
        trip_id: Optional[str] = None,
        user_id: Optional[str] = None,
        plan: Optional[Dict[str, Any]] = None,
    ) -> AgentRun:
        run = AgentRun(
            trip_id=trip_id,
            user_id=user_id,
            trigger_type=trigger_type,
            user_request=user_request,
            orchestrator_plan_json=plan or {},
            status="running",
            started_at=datetime.now(timezone.utc),
        )
        self.db.add(run)
        self.db.flush()
        self.db.add(
            AuditLog(
                user_id=user_id,
                trip_id=trip_id,
                agent_run_id=run.id,
                actor_type="orchestrator",
                actor_name="central_orchestrator",
                action="start_agent_run",
                entity_type="agent_runs",
                entity_id=run.id,
                source_label="orchestration",
                evidence_json={"trigger_type": trigger_type, "plan": plan or {}},
            )
        )
        return run

    def create_task(
        self,
        *,
        agent_run: AgentRun,
        agent_name: str,
        task_name: str,
        sequence_order: int,
        input_payload: Dict[str, Any],
    ) -> AgentTask:
        task = AgentTask(
            agent_run_id=agent_run.id,
            agent_name=agent_name,
            task_name=task_name,
            sequence_order=sequence_order,
            status="running",
            input_json=input_payload,
            started_at=datetime.now(timezone.utc),
        )
        self.db.add(task)
        self.db.flush()
        return task

    def complete_task(self, task: AgentTask, response: AgentResponse) -> AgentTask:
        validated = AgentResponse.model_validate(response)
        task.status = "awaiting_approval" if validated.requires_approval else "completed"
        task.output_json = validated.result
        task.evidence_json = [ev.model_dump() for ev in validated.evidence]
        task.warnings_json = list(validated.warnings)
        task.confidence = validated.confidence
        task.requires_approval = validated.requires_approval
        task.completed_at = datetime.now(timezone.utc)
        self.db.flush()
        return task

    def fail_task(self, task: AgentTask, error_message: str) -> AgentTask:
        task.status = "failed"
        task.error_message = error_message
        task.completed_at = datetime.now(timezone.utc)
        self.db.flush()
        return task

    def finish_run(
        self,
        agent_run: AgentRun,
        *,
        status: str,
        final_summary: str,
    ) -> AgentRun:
        agent_run.status = status
        agent_run.final_summary = final_summary
        agent_run.completed_at = datetime.now(timezone.utc)
        self.db.flush()
        self.db.add(
            AuditLog(
                user_id=agent_run.user_id,
                trip_id=agent_run.trip_id,
                agent_run_id=agent_run.id,
                actor_type="orchestrator",
                actor_name="central_orchestrator",
                action="finish_agent_run",
                entity_type="agent_runs",
                entity_id=agent_run.id,
                source_label="orchestration",
                evidence_json={"status": status, "final_summary": final_summary},
            )
        )
        return agent_run
