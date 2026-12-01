from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.agents.replanning_agent import ItineraryReplanningAgent
from app.db.session import get_db
from app.models import Approval, DisruptionCase, ItineraryVersion, RecoveryOption, Trip
from app.schemas.replanning import (
    ApprovalDecisionRequest,
    ApprovalRead,
    GenerateRecoveryRequest,
    RecoveryOptionRead,
    ReplanGenerationResponse,
)

router = APIRouter(tags=["replanning_and_approvals"])


def _serialize_option(db: Session, opt: RecoveryOption) -> RecoveryOptionRead:
    prop_ver = db.get(ItineraryVersion, opt.proposed_version_id) if opt.proposed_version_id else None
    app_row = (
        db.query(Approval)
        .filter(Approval.recovery_option_id == opt.id)
        .order_by(Approval.created_at.desc())
        .first()
    )
    return RecoveryOptionRead(
        id=opt.id,
        disruption_case_id=opt.disruption_case_id,
        trip_id=opt.trip_id,
        proposed_version_id=opt.proposed_version_id,
        proposed_version_number=prop_ver.version_number if prop_ver else None,
        approval_id=app_row.id if app_row else None,
        title=opt.title,
        strategy=opt.strategy,
        description=opt.description,
        estimated_cost_delta_inr=float(opt.estimated_cost_delta_inr),
        estimated_time_delta_minutes=opt.estimated_time_delta_minutes,
        comparison_diff_json=opt.comparison_diff_json,
        confidence=opt.confidence,
        is_recommended=opt.is_recommended,
        is_synthetic=opt.is_synthetic,
        status=opt.status,
        created_at=opt.created_at,
    )


def _serialize_approval(db: Session, app_row: Approval) -> ApprovalRead:
    opt = db.get(RecoveryOption, app_row.recovery_option_id) if app_row.recovery_option_id else None
    return ApprovalRead(
        id=app_row.id,
        trip_id=app_row.trip_id,
        disruption_case_id=app_row.disruption_case_id,
        recovery_option_id=app_row.recovery_option_id,
        proposed_version_id=app_row.proposed_version_id,
        action_type=app_row.action_type,
        title=app_row.title,
        description=app_row.description,
        requested_by_agent=app_row.requested_by_agent,
        status=app_row.status,
        decision_note=app_row.decision_note,
        decided_at=app_row.decided_at,
        payload_json=app_row.payload_json,
        created_at=app_row.created_at,
        comparison_diff=opt.comparison_diff_json if opt else None,
    )


@router.post(
    "/trips/{trip_id}/replan",
    response_model=ReplanGenerationResponse,
    status_code=status.HTTP_201_CREATED,
)
def generate_recovery_options(
    trip_id: str,
    payload: GenerateRecoveryRequest,
    db: Session = Depends(get_db),
) -> ReplanGenerationResponse:
    trip = db.get(Trip, trip_id)
    if trip is None:
        raise HTTPException(status_code=404, detail=f"Trip '{trip_id}' was not found.")
    case = db.get(DisruptionCase, payload.disruption_case_id)
    if case is None or case.trip_id != trip.id:
        raise HTTPException(
            status_code=404,
            detail=f"Disruption case '{payload.disruption_case_id}' was not found for this trip.",
        )

    agent = ItineraryReplanningAgent(db)
    options, agent_resp = agent.generate_recovery_options(trip, case)
    return ReplanGenerationResponse(
        disruption_case_id=case.id,
        options=[_serialize_option(db, o) for o in options],
        agent_response=agent_resp,
    )


@router.get("/trips/{trip_id}/recovery-options", response_model=List[RecoveryOptionRead])
def list_recovery_options(
    trip_id: str,
    disruption_case_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[RecoveryOptionRead]:
    trip = db.get(Trip, trip_id)
    if trip is None:
        raise HTTPException(status_code=404, detail=f"Trip '{trip_id}' was not found.")
    query = db.query(RecoveryOption).filter(RecoveryOption.trip_id == trip_id)
    if disruption_case_id:
        query = query.filter(RecoveryOption.disruption_case_id == disruption_case_id)
    opts = query.order_by(RecoveryOption.is_recommended.desc(), RecoveryOption.created_at.desc()).all()
    return [_serialize_option(db, o) for o in opts]


@router.get("/approvals", response_model=List[ApprovalRead])
def list_approvals(
    trip_id: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
) -> List[ApprovalRead]:
    query = db.query(Approval)
    if trip_id:
        query = query.filter(Approval.trip_id == trip_id)
    if status_filter:
        query = query.filter(Approval.status == status_filter)
    rows = query.order_by(Approval.created_at.desc()).all()
    return [_serialize_approval(db, r) for r in rows]


@router.post("/approvals/{approval_id}/decide", response_model=ApprovalRead)
def decide_approval(
    approval_id: str,
    payload: ApprovalDecisionRequest,
    db: Session = Depends(get_db),
) -> ApprovalRead:
    app_row = db.get(Approval, approval_id)
    if app_row is None:
        raise HTTPException(status_code=404, detail=f"Approval '{approval_id}' was not found.")
    agent = ItineraryReplanningAgent(db)
    try:
        updated = agent.apply_approval_decision(
            app_row,
            decision=payload.decision,
            decision_note=payload.decision_note,
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return _serialize_approval(db, updated)
