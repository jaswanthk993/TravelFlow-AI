from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.agents.disruption_agent import DisruptionMonitoringAgent
from app.db.session import get_db
from app.models import DisruptionCase, Notification, TravelEvent, Trip
from app.schemas.disruption import (
    AffectedItemSummary,
    DisruptionCaseRead,
    DisruptionReportResponse,
    ManualDisruptionRequest,
    NotificationRead,
    SimulateFlightDisruptionRequest,
    TravelEventRead,
)

router = APIRouter(tags=["disruptions_and_notifications"])


def _get_trip_or_404(db: Session, trip_id: str) -> Trip:
    trip = db.get(Trip, trip_id)
    if trip is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Trip '{trip_id}' was not found.",
        )
    return trip


def _serialize_case(db: Session, case: DisruptionCase) -> DisruptionCaseRead:
    event = db.get(TravelEvent, case.travel_event_id)
    assert event is not None
    raw_affected = (case.impact_analysis_json or {}).get("affected_items", [])
    affected = [AffectedItemSummary(**item) for item in raw_affected]
    return DisruptionCaseRead(
        id=case.id,
        trip_id=case.trip_id,
        travel_event_id=case.travel_event_id,
        severity=case.severity,
        status=case.status,
        summary=case.summary,
        affected_item_ids_json=case.affected_item_ids_json,
        impact_analysis_json=case.impact_analysis_json,
        created_at=case.created_at,
        travel_event=TravelEventRead.model_validate(event),
        affected_items=affected,
    )


@router.get("/trips/{trip_id}/disruptions", response_model=List[DisruptionCaseRead])
def list_trip_disruptions(trip_id: str, db: Session = Depends(get_db)) -> List[DisruptionCaseRead]:
    _get_trip_or_404(db, trip_id)
    cases = (
        db.query(DisruptionCase)
        .filter(DisruptionCase.trip_id == trip_id)
        .order_by(DisruptionCase.created_at.desc())
        .all()
    )
    return [_serialize_case(db, c) for c in cases]


@router.post(
    "/trips/{trip_id}/disruptions/simulate",
    response_model=DisruptionReportResponse,
    status_code=status.HTTP_201_CREATED,
)
def simulate_flight_disruption(
    trip_id: str,
    payload: SimulateFlightDisruptionRequest,
    db: Session = Depends(get_db),
) -> DisruptionReportResponse:
    trip = _get_trip_or_404(db, trip_id)
    agent = DisruptionMonitoringAgent(db)
    case, _, _, agent_resp = agent.simulate_flight_disruption(trip, payload)
    return DisruptionReportResponse(
        disruption_case=_serialize_case(db, case),
        agent_response=agent_resp,
    )


@router.post(
    "/trips/{trip_id}/disruptions/manual",
    response_model=DisruptionReportResponse,
    status_code=status.HTTP_201_CREATED,
)
def submit_manual_disruption(
    trip_id: str,
    payload: ManualDisruptionRequest,
    db: Session = Depends(get_db),
) -> DisruptionReportResponse:
    trip = _get_trip_or_404(db, trip_id)
    agent = DisruptionMonitoringAgent(db)
    case, _, _, agent_resp = agent.ingest_manual_disruption(trip, payload)
    return DisruptionReportResponse(
        disruption_case=_serialize_case(db, case),
        agent_response=agent_resp,
    )


@router.post(
    "/trips/{trip_id}/disruptions/upload",
    response_model=DisruptionReportResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_cancellation_notice(
    trip_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> DisruptionReportResponse:
    trip = _get_trip_or_404(db, trip_id)
    raw_bytes = await file.read()
    agent = DisruptionMonitoringAgent(db)
    try:
        case, _, _, agent_resp = agent.ingest_uploaded_notice(
            trip,
            filename=file.filename or "notice.txt",
            raw_bytes=raw_bytes,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return DisruptionReportResponse(
        disruption_case=_serialize_case(db, case),
        agent_response=agent_resp,
    )


@router.get("/notifications", response_model=List[NotificationRead])
def list_notifications(
    user_id: Optional[str] = Query(default=None),
    unread_only: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> List[NotificationRead]:
    query = db.query(Notification)
    if user_id:
        query = query.filter(Notification.user_id == user_id)
    if unread_only:
        query = query.filter(Notification.is_read.is_(False))
    rows = query.order_by(Notification.created_at.desc()).all()
    return [NotificationRead.model_validate(n) for n in rows]


@router.patch("/notifications/{notification_id}/read", response_model=NotificationRead)
def mark_notification_read(
    notification_id: str,
    db: Session = Depends(get_db),
) -> NotificationRead:
    note = db.get(Notification, notification_id)
    if note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Notification '{notification_id}' was not found.",
        )
    note.is_read = True
    db.commit()
    db.refresh(note)
    return NotificationRead.model_validate(note)
