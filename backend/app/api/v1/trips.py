from datetime import date, timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.agents.planning_agent import TripPlanningAgent, TripToolBox, evaluate_version_conflicts
from app.agents.preference_agent import PersonalPreferenceAgent
from app.db.seed_dubai import DUBAI_DESTINATION_ID, seed_synthetic_dubai_catalog
from app.db.session import get_db
from app.models import (
    Activity,
    Destination,
    ItineraryDay,
    ItineraryItem,
    ItineraryVersion,
    Place,
    Trip,
    User,
)
from app.planning.route_graph import build_place_graph, compute_route_summary
from app.schemas.traveller import OnboardingSubmitRequest
from app.schemas.trip import (
    DemoDubaiTripRequest,
    DestinationRead,
    ItineraryDayRead,
    ItineraryItemCreate,
    ItineraryItemRead,
    ItineraryItemUpdate,
    ItineraryVersionSummary,
    ScheduleConflictRead,
    TripCreateRequest,
    TripDetailRead,
    TripGenerationResponse,
    TripSummaryRead,
)

router = APIRouter(tags=["trips"])


def _build_trip_summary(db: Session, trip: Trip) -> TripSummaryRead:
    dest = db.get(Destination, trip.destination_id)
    versions = db.query(ItineraryVersion).filter(ItineraryVersion.trip_id == trip.id).all()
    active_ver = db.get(ItineraryVersion, trip.active_version_id) if trip.active_version_id else None
    est_cost = float(active_ver.total_estimated_cost_inr) if active_ver else 0.0
    return TripSummaryRead(
        id=trip.id,
        user_id=trip.user_id,
        destination_id=trip.destination_id,
        destination_name=dest.name if dest else "Unknown",
        title=trip.title,
        status=trip.status,
        start_date=trip.start_date,
        end_date=trip.end_date,
        duration_days=trip.duration_days,
        traveller_count=trip.traveller_count,
        budget_limit_inr=float(trip.budget_limit_inr),
        active_version_id=trip.active_version_id,
        version_count=len(versions),
        total_estimated_cost_inr=est_cost,
        is_synthetic=trip.is_synthetic,
        created_at=trip.created_at,
    )


def _build_trip_detail(
    db: Session,
    trip: Trip,
    version_id: Optional[str] = None,
) -> TripDetailRead:
    summary = _build_trip_summary(db, trip)
    versions = (
        db.query(ItineraryVersion)
        .filter(ItineraryVersion.trip_id == trip.id)
        .order_by(ItineraryVersion.version_number.desc())
        .all()
    )
    target_version_id = version_id or trip.active_version_id or (versions[0].id if versions else None)
    active_ver = db.get(ItineraryVersion, target_version_id) if target_version_id else None

    days_out: List[ItineraryDayRead] = []
    conflicts_out: List[ScheduleConflictRead] = []
    route_metrics = {"total_transit_minutes": 0, "total_distance_km": 0.0}

    if active_ver is not None:
        places = db.query(Place).filter(Place.destination_id == trip.destination_id).all()
        places_by_id = {p.id: p for p in places}
        graph = build_place_graph(places)

        day_rows = (
            db.query(ItineraryDay)
            .filter(ItineraryDay.version_id == active_ver.id)
            .order_by(ItineraryDay.day_number.asc())
            .all()
        )
        for day_row in day_rows:
            item_rows = (
                db.query(ItineraryItem, Place, Activity)
                .outerjoin(Place, ItineraryItem.place_id == Place.id)
                .outerjoin(Activity, ItineraryItem.activity_id == Activity.id)
                .filter(ItineraryItem.itinerary_day_id == day_row.id)
                .order_by(ItineraryItem.start_time.asc(), ItineraryItem.sort_order.asc())
                .all()
            )
            items_out: List[ItineraryItemRead] = []
            day_place_ids: List[str] = []
            for item, place, activity in item_rows:
                if item.place_id and item.place_id in places_by_id:
                    day_place_ids.append(item.place_id)
                items_out.append(
                    ItineraryItemRead(
                        id=item.id,
                        itinerary_day_id=item.itinerary_day_id,
                        activity_id=item.activity_id,
                        place_id=item.place_id,
                        place_name=place.name if place else None,
                        category=activity.category if activity else (place.category if place else item.item_type),
                        latitude=place.latitude if place else None,
                        longitude=place.longitude if place else None,
                        open_time=activity.open_time if activity else None,
                        close_time=activity.close_time if activity else None,
                        title=item.title,
                        item_type=item.item_type,
                        start_time=item.start_time,
                        end_time=item.end_time,
                        sort_order=item.sort_order,
                        travel_time_minutes=item.travel_time_minutes,
                        estimated_cost_inr=float(item.estimated_cost_inr),
                        status=item.status,
                        booking_status=item.booking_status,
                        rationale=item.rationale,
                        is_synthetic=item.is_synthetic,
                    )
                )

            day_route = compute_route_summary(graph, day_place_ids)
            route_metrics["total_transit_minutes"] += int(day_route["total_transit_minutes"])
            route_metrics["total_distance_km"] = round(
                route_metrics["total_distance_km"] + day_route["total_distance_km"], 2
            )

            days_out.append(
                ItineraryDayRead(
                    id=day_row.id,
                    day_number=day_row.day_number,
                    date=day_row.date,
                    theme=day_row.theme,
                    notes=day_row.notes,
                    items=items_out,
                )
            )

        raw_conflicts = evaluate_version_conflicts(db, trip, active_ver.id)
        conflicts_out = [
            ScheduleConflictRead(
                conflict_type=c.conflict_type,
                severity=c.severity,
                day_number=c.day_number,
                item_ids=c.item_ids,
                message=c.message,
            )
            for c in raw_conflicts
        ]

    return TripDetailRead(
        trip=summary,
        active_version=ItineraryVersionSummary.model_validate(active_ver) if active_ver else None,
        versions=[ItineraryVersionSummary.model_validate(v) for v in versions],
        days=days_out,
        conflicts=conflicts_out,
        route_metrics=route_metrics,
    )


def _get_trip_or_404(db: Session, trip_id: str) -> Trip:
    trip = db.get(Trip, trip_id)
    if trip is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Trip '{trip_id}' was not found.",
        )
    return trip


@router.get("/destinations", response_model=List[DestinationRead])
def list_destinations(db: Session = Depends(get_db)) -> List[DestinationRead]:
    seed_synthetic_dubai_catalog(db)
    destinations = db.query(Destination).order_by(Destination.name.asc()).all()
    results: List[DestinationRead] = []
    for dest in destinations:
        results.append(
            DestinationRead(
                id=dest.id,
                name=dest.name,
                country=dest.country,
                city=dest.city,
                timezone=dest.timezone,
                currency=dest.currency,
                latitude=dest.latitude,
                longitude=dest.longitude,
                description=dest.description,
                is_synthetic=dest.is_synthetic,
                place_count=db.query(Place).filter(Place.destination_id == dest.id).count(),
                activity_count=db.query(Activity).filter(Activity.destination_id == dest.id).count(),
            )
        )
    return results


@router.get("/trips", response_model=List[TripSummaryRead])
def list_trips(
    user_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[TripSummaryRead]:
    query = db.query(Trip)
    if user_id:
        query = query.filter(Trip.user_id == user_id)
    trips = query.order_by(Trip.created_at.desc()).all()
    return [_build_trip_summary(db, t) for t in trips]


@router.post("/trips", response_model=TripGenerationResponse, status_code=status.HTTP_201_CREATED)
def create_trip(payload: TripCreateRequest, db: Session = Depends(get_db)) -> TripGenerationResponse:
    user = db.get(User, payload.user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Traveller '{payload.user_id}' was not found.",
        )

    if payload.destination_id == DUBAI_DESTINATION_ID:
        seed_synthetic_dubai_catalog(db)

    dest = db.get(Destination, payload.destination_id)
    if dest is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Destination '{payload.destination_id}' was not found.",
        )

    toolbox = TripToolBox(db)
    trip = toolbox.create_trip_record(payload, user)
    db.commit()

    agent = TripPlanningAgent(db)
    _, agent_resp = agent.generate_itinerary(trip, change_summary="Initial v1 itinerary generated")
    detail = _build_trip_detail(db, trip)
    return TripGenerationResponse(detail=detail, agent_response=agent_resp)


@router.post("/trips/demo-dubai", response_model=TripGenerationResponse, status_code=status.HTTP_201_CREATED)
def create_demo_dubai_trip(
    payload: Optional[DemoDubaiTripRequest] = None,
    db: Session = Depends(get_db),
) -> TripGenerationResponse:
    """One-click synthetic 5-day Dubai solo trip (₹60,000 budget)."""
    seed_synthetic_dubai_catalog(db)

    user: Optional[User] = None
    if payload and payload.user_id:
        user = db.get(User, payload.user_id)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Traveller '{payload.user_id}' was not found.",
            )
    else:
        pref_agent = PersonalPreferenceAgent(db)
        onb_resp = pref_agent.complete_onboarding(
            OnboardingSubmitRequest(
                email="aarav.demo@travelflow.local",
                full_name="Aarav Mehta (Synthetic Demo)",
                home_city="Bengaluru",
                preferred_currency="INR",
                interests=["technology", "sightseeing", "food", "shopping"],
                budget_limit_inr=60000.0,
                transport_mode="metro_and_taxi",
                travel_pace="balanced",
                travel_notes="Solo 5-day Dubai trip; prefer indoor AC stops midday and metro.",
            )
        )
        user = db.get(User, onb_resp.result["user_id"])

    assert user is not None
    start_dt = (payload.start_date if payload and payload.start_date else None) or (
        date.today() + timedelta(days=14)
    )
    req = TripCreateRequest(
        user_id=user.id,
        destination_id=DUBAI_DESTINATION_ID,
        title="Dubai 5-Day Autonomous Demo Trip (Synthetic)",
        start_date=start_dt,
        duration_days=5,
        traveller_count=1,
        budget_limit_inr=60000.0,
        notes="Synthetic Dubai demo: technology, sightseeing, food, and shopping within ₹60,000.",
    )
    toolbox = TripToolBox(db)
    trip = toolbox.create_trip_record(req, user)
    db.commit()

    agent = TripPlanningAgent(db)
    _, agent_resp = agent.generate_itinerary(trip, change_summary="Initial v1 Dubai demo itinerary")
    detail = _build_trip_detail(db, trip)
    return TripGenerationResponse(detail=detail, agent_response=agent_resp)


@router.get("/trips/{trip_id}", response_model=TripDetailRead)
def get_trip_detail(
    trip_id: str,
    version_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> TripDetailRead:
    trip = _get_trip_or_404(db, trip_id)
    if version_id:
        ver = db.get(ItineraryVersion, version_id)
        if ver is None or ver.trip_id != trip.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Itinerary version '{version_id}' was not found for this trip.",
            )
    return _build_trip_detail(db, trip, version_id=version_id)


@router.post("/trips/{trip_id}/generate", response_model=TripGenerationResponse)
def regenerate_trip_itinerary(trip_id: str, db: Session = Depends(get_db)) -> TripGenerationResponse:
    """Generate a new itinerary version while preserving all previous versions."""
    trip = _get_trip_or_404(db, trip_id)
    agent = TripPlanningAgent(db)
    _, agent_resp = agent.generate_itinerary(
        trip,
        change_summary="Regenerated itinerary version (previous versions preserved)",
    )
    detail = _build_trip_detail(db, trip)
    return TripGenerationResponse(detail=detail, agent_response=agent_resp)


@router.post("/trips/{trip_id}/items", response_model=TripDetailRead, status_code=status.HTTP_201_CREATED)
def add_itinerary_item(
    trip_id: str,
    payload: ItineraryItemCreate,
    db: Session = Depends(get_db),
) -> TripDetailRead:
    trip = _get_trip_or_404(db, trip_id)
    if not trip.active_version_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Trip has no active itinerary version yet.",
        )
    version = db.get(ItineraryVersion, trip.active_version_id)
    assert version is not None
    toolbox = TripToolBox(db)
    try:
        toolbox.add_item_to_version(trip, version, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    db.commit()
    return _build_trip_detail(db, trip)


@router.patch("/trips/{trip_id}/items/{item_id}", response_model=TripDetailRead)
def update_itinerary_item(
    trip_id: str,
    item_id: str,
    payload: ItineraryItemUpdate,
    db: Session = Depends(get_db),
) -> TripDetailRead:
    trip = _get_trip_or_404(db, trip_id)
    item = db.get(ItineraryItem, item_id)
    if item is None or item.trip_id != trip.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Itinerary item '{item_id}' was not found.",
        )
    toolbox = TripToolBox(db)
    toolbox.update_item(trip, item, payload)
    db.commit()
    return _build_trip_detail(db, trip)


@router.get("/trips/{trip_id}/conflicts", response_model=List[ScheduleConflictRead])
def get_trip_conflicts(
    trip_id: str,
    version_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[ScheduleConflictRead]:
    trip = _get_trip_or_404(db, trip_id)
    target_version = version_id or trip.active_version_id
    if not target_version:
        return []
    conflicts = evaluate_version_conflicts(db, trip, target_version)
    return [
        ScheduleConflictRead(
            conflict_type=c.conflict_type,
            severity=c.severity,
            day_number=c.day_number,
            item_ids=c.item_ids,
            message=c.message,
        )
        for c in conflicts
    ]
