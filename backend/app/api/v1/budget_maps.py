from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.agents.budget_agent import BudgetManagementAgent, BudgetToolBox
from app.db.session import get_db
from app.models import Activity, Destination, Expense, ItineraryDay, ItineraryItem, Place, Trip
from app.planning.route_graph import build_place_graph, compute_route_summary
from app.schemas.budget import (
    BudgetAnalysisResponse,
    BudgetOverviewRead,
    ExpenseCreate,
    ExpenseRead,
    MapDayRouteRead,
    MapMarkerRead,
    TripMapRead,
)

router = APIRouter(tags=["budget_and_maps"])


def _get_trip_or_404(db: Session, trip_id: str) -> Trip:
    trip = db.get(Trip, trip_id)
    if trip is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Trip '{trip_id}' was not found.",
        )
    return trip


@router.get("/trips/{trip_id}/budget", response_model=BudgetOverviewRead)
def get_trip_budget(trip_id: str, db: Session = Depends(get_db)) -> BudgetOverviewRead:
    trip = _get_trip_or_404(db, trip_id)
    agent = BudgetManagementAgent(db)
    overview = agent.build_overview(trip, include_suggestions=True)
    db.commit()
    return overview


@router.post("/trips/{trip_id}/budget/analyze", response_model=BudgetAnalysisResponse)
def analyze_trip_budget(trip_id: str, db: Session = Depends(get_db)) -> BudgetAnalysisResponse:
    trip = _get_trip_or_404(db, trip_id)
    agent = BudgetManagementAgent(db)
    overview, agent_resp = agent.analyze(trip)
    return BudgetAnalysisResponse(overview=overview, agent_response=agent_resp)


@router.post(
    "/trips/{trip_id}/expenses",
    response_model=ExpenseRead,
    status_code=status.HTTP_201_CREATED,
)
def add_trip_expense(
    trip_id: str,
    payload: ExpenseCreate,
    db: Session = Depends(get_db),
) -> ExpenseRead:
    trip = _get_trip_or_404(db, trip_id)
    toolbox = BudgetToolBox(db)
    expense = toolbox.add_expense(trip, payload)
    db.commit()
    db.refresh(expense)
    return ExpenseRead.model_validate(expense)


@router.delete("/trips/{trip_id}/expenses/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_trip_expense(
    trip_id: str,
    expense_id: str,
    db: Session = Depends(get_db),
) -> None:
    trip = _get_trip_or_404(db, trip_id)
    expense = db.get(Expense, expense_id)
    if expense is None or expense.trip_id != trip.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Expense '{expense_id}' was not found for trip '{trip_id}'.",
        )
    toolbox = BudgetToolBox(db)
    toolbox.delete_expense(trip, expense)
    db.commit()


@router.get("/trips/{trip_id}/map", response_model=TripMapRead)
def get_trip_map_data(trip_id: str, db: Session = Depends(get_db)) -> TripMapRead:
    trip = _get_trip_or_404(db, trip_id)
    dest = db.get(Destination, trip.destination_id)
    places = db.query(Place).filter(Place.destination_id == trip.destination_id).all()
    graph = build_place_graph(places)

    center_lat = dest.latitude if dest else 25.2048
    center_lon = dest.longitude if dest else 55.2708
    all_markers: List[MapMarkerRead] = []
    day_routes: List[MapDayRouteRead] = []
    total_km = 0.0
    total_min = 0

    if trip.active_version_id:
        day_rows = (
            db.query(ItineraryDay)
            .filter(ItineraryDay.version_id == trip.active_version_id)
            .order_by(ItineraryDay.day_number.asc())
            .all()
        )
        for day_row in day_rows:
            rows = (
                db.query(ItineraryItem, Place, Activity)
                .outerjoin(Place, ItineraryItem.place_id == Place.id)
                .outerjoin(Activity, ItineraryItem.activity_id == Activity.id)
                .filter(
                    ItineraryItem.itinerary_day_id == day_row.id,
                    ItineraryItem.status != "cancelled",
                )
                .order_by(ItineraryItem.start_time.asc(), ItineraryItem.sort_order.asc())
                .all()
            )
            day_markers: List[MapMarkerRead] = []
            day_coords: List[List[float]] = []
            day_place_ids: List[str] = []

            for item, place, activity in rows:
                if place is None:
                    continue
                marker = MapMarkerRead(
                    item_id=item.id,
                    place_id=place.id,
                    place_name=place.name,
                    title=item.title,
                    category=activity.category if activity else place.category,
                    day_number=day_row.day_number,
                    start_time=item.start_time,
                    end_time=item.end_time,
                    latitude=place.latitude,
                    longitude=place.longitude,
                    estimated_cost_inr=float(item.estimated_cost_inr),
                    travel_time_minutes=item.travel_time_minutes,
                    status=item.status,
                    is_synthetic=item.is_synthetic,
                )
                day_markers.append(marker)
                all_markers.append(marker)
                day_coords.append([place.latitude, place.longitude])
                day_place_ids.append(place.id)

            route_summary = compute_route_summary(graph, day_place_ids)
            total_km = round(total_km + float(route_summary["total_distance_km"]), 2)
            total_min += int(route_summary["total_transit_minutes"])

            day_routes.append(
                MapDayRouteRead(
                    day_number=day_row.day_number,
                    date=day_row.date.isoformat(),
                    theme=day_row.theme,
                    total_distance_km=float(route_summary["total_distance_km"]),
                    total_transit_minutes=int(route_summary["total_transit_minutes"]),
                    coordinates=day_coords,
                    markers=day_markers,
                )
            )

    return TripMapRead(
        trip_id=trip.id,
        trip_title=trip.title,
        destination_name=dest.name if dest else "Dubai",
        center_lat=center_lat,
        center_lon=center_lon,
        total_distance_km=total_km,
        total_transit_minutes=total_min,
        day_routes=day_routes,
        markers=all_markers,
    )
