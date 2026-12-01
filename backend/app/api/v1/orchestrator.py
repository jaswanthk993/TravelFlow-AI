from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.agents.assistant_agent import PersonalTravelAssistantAgent
from app.db.session import get_db
from app.models import AgentRun, AgentTask, AuditLog, Trip
from app.orchestrator.registry import build_default_registries
from app.orchestrator.workflow_manager import CentralOrchestrator
from app.schemas.orchestrator import (
    AgentRunRead,
    AgentSpecRead,
    AgentTaskRead,
    AssistantBriefingRead,
    AuditLogRead,
    OrchestratorRunCreate,
    RegistryOverviewRead,
    ToolSpecRead,
)

router = APIRouter(tags=["orchestrator_and_assistant"])


def _serialize_run(db: Session, run: AgentRun) -> AgentRunRead:
    tasks = (
        db.query(AgentTask)
        .filter(AgentTask.agent_run_id == run.id)
        .order_by(AgentTask.sequence_order.asc())
        .all()
    )
    return AgentRunRead(
        id=run.id,
        trip_id=run.trip_id,
        user_id=run.user_id,
        trigger_type=run.trigger_type,
        user_request=run.user_request,
        orchestrator_plan_json=run.orchestrator_plan_json,
        status=run.status,
        final_summary=run.final_summary,
        started_at=run.started_at,
        completed_at=run.completed_at,
        tasks=[AgentTaskRead.model_validate(t) for t in tasks],
    )


@router.get("/orchestrator/registry", response_model=RegistryOverviewRead)
def get_orchestrator_registry() -> RegistryOverviewRead:
    agent_reg, tool_reg = build_default_registries()
    return RegistryOverviewRead(
        agents=[
            AgentSpecRead(
                name=a.name,
                display_name=a.display_name,
                role=a.role,
                capabilities=a.capabilities,
                allowed_tools=a.allowed_tools,
                status=a.status,
            )
            for a in agent_reg.list_agents()
        ],
        tools=[
            ToolSpecRead(
                name=t.name,
                owner_agent=t.owner_agent,
                description=t.description,
                mutates_state=t.mutates_state,
                requires_approval=t.requires_approval,
            )
            for t in tool_reg.list_tools()
        ],
    )


@router.post("/orchestrator/runs", response_model=AgentRunRead, status_code=status.HTTP_201_CREATED)
def trigger_orchestrator_run(
    payload: OrchestratorRunCreate,
    db: Session = Depends(get_db),
) -> AgentRunRead:
    orchestrator = CentralOrchestrator(db)
    run = orchestrator.execute_run(
        trigger_type=payload.trigger_type,
        user_request=payload.user_request,
        trip_id=payload.trip_id,
        user_id=payload.user_id,
    )
    return _serialize_run(db, run)


@router.get("/orchestrator/runs", response_model=List[AgentRunRead])
def list_orchestrator_runs(
    trip_id: Optional[str] = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
) -> List[AgentRunRead]:
    query = db.query(AgentRun)
    if trip_id:
        query = query.filter(AgentRun.trip_id == trip_id)
    runs = query.order_by(AgentRun.started_at.desc()).limit(limit).all()
    return [_serialize_run(db, r) for r in runs]


@router.get("/orchestrator/runs/{run_id}", response_model=AgentRunRead)
def get_orchestrator_run(run_id: str, db: Session = Depends(get_db)) -> AgentRunRead:
    run = db.get(AgentRun, run_id)
    if run is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Agent run '{run_id}' was not found.",
        )
    return _serialize_run(db, run)


@router.get("/trips/{trip_id}/assistant", response_model=AssistantBriefingRead)
def get_trip_assistant_briefing(trip_id: str, db: Session = Depends(get_db)) -> AssistantBriefingRead:
    trip = db.get(Trip, trip_id)
    if trip is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Trip '{trip_id}' was not found.",
        )
    agent = PersonalTravelAssistantAgent(db)
    briefing, agent_resp = agent.generate_briefing(trip)
    db.commit()
    return AssistantBriefingRead(**briefing, agent_response=agent_resp)


@router.get("/audit-logs", response_model=List[AuditLogRead])
def list_audit_logs(
    trip_id: Optional[str] = Query(default=None),
    user_id: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> List[AuditLogRead]:
    query = db.query(AuditLog)
    if trip_id:
        query = query.filter(AuditLog.trip_id == trip_id)
    if user_id:
        query = query.filter(AuditLog.user_id == user_id)
    rows = query.order_by(AuditLog.created_at.desc()).limit(limit).all()
    return [AuditLogRead.model_validate(r) for r in rows]
