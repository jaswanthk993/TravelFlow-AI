"""Trip Planning Agent and registered trip/itinerary tools."""

from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Dict, List, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.seed_dubai import DUBAI_DESTINATION_ID, seed_synthetic_dubai_catalog
from app.models import (
    Activity,
    AuditLog,
    Budget,
    Destination,
    Expense,
    ItineraryDay,
    ItineraryItem,
    ItineraryVersion,
    Place,
    TravellerPreference,
    Trip,
    TripMember,
    User,
)
from app.planning.route_graph import build_place_graph, compute_route_summary
from app.planning.scheduler import (
    ScheduleConflict,
    detect_schedule_conflicts,
    optimize_multiday_schedule,
    parse_hhmm_to_minutes,
)
from app.providers.base import BaseModelProvider, ModelCompletionRequest, get_model_provider
from app.schemas.agent import AgentResponse, EvidenceItem
from app.schemas.trip import ItineraryItemCreate, ItineraryItemUpdate, TripCreateRequest


class TripToolBox:
    """Registered tools for creating trips and managing versioned itineraries."""

    def __init__(self, db: Session):
        self.db = db

    def _audit(
        self,
        *,
        user_id: Optional[str],
        trip_id: Optional[str],
        actor_type: str,
        actor_name: str,
        action: str,
        entity_type: str,
        entity_id: Optional[str],
        source_label: str,
        evidence: Dict[str, Any],
        before_state: Optional[Dict[str, Any]] = None,
        after_state: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.db.add(
            AuditLog(
                user_id=user_id,
                trip_id=trip_id,
                actor_type=actor_type,
                actor_name=actor_name,
                action=action,
                entity_type=entity_type,
                entity_id=entity_id,
                source_label=source_label,
                evidence_json=evidence,
                before_state_json=before_state,
                after_state_json=after_state,
            )
        )

    def create_trip_record(self, payload: TripCreateRequest, user: User) -> Trip:
        end_dt = payload.start_date + timedelta(days=payload.duration_days - 1)
        trip = Trip(
            user_id=user.id,
            destination_id=payload.destination_id,
            title=payload.title,
            status="draft",
            start_date=payload.start_date,
            end_date=end_dt,
            duration_days=payload.duration_days,
            traveller_count=payload.traveller_count,
            budget_limit_inr=Decimal(str(round(payload.budget_limit_inr, 2))),
            notes=payload.notes,
            is_synthetic=True,
        )
        self.db.add(trip)
        self.db.flush()

        self.db.add(
            TripMember(
                trip_id=trip.id,
                user_id=user.id,
                name=user.full_name,
                role="lead",
                email=user.email,
            )
        )

        budget = Budget(
            trip_id=trip.id,
            currency=user.preferred_currency or "INR",
            total_budget_inr=Decimal(str(round(payload.budget_limit_inr, 2))),
            estimated_total_inr=Decimal("0.00"),
            actual_spent_inr=Decimal("0.00"),
            category_allocations_json={
                "flights": round(payload.budget_limit_inr * 0.40, 2),
                "accommodation": round(payload.budget_limit_inr * 0.25, 2),
                "activities": round(payload.budget_limit_inr * 0.20, 2),
                "food": round(payload.budget_limit_inr * 0.10, 2),
                "shopping": round(payload.budget_limit_inr * 0.05, 2),
            },
            alert_threshold_pct=85,
        )
        self.db.add(budget)
        self.db.flush()

        self._audit(
            user_id=user.id,
            trip_id=trip.id,
            actor_type="user",
            actor_name=user.full_name,
            action="create_trip",
            entity_type="trips",
            entity_id=trip.id,
            source_label="user_input",
            evidence={"destination_id": payload.destination_id, "duration_days": payload.duration_days},
            after_state={"title": trip.title, "budget_limit_inr": float(trip.budget_limit_inr)},
        )
        return trip

    def save_itinerary_version(
        self,
        *,
        trip: Trip,
        day_specs: List[Dict[str, Any]],
        change_summary: str,
        created_by_agent: str,
        status: str = "approved",
        set_active: bool = True,
        parent_version_id: Optional[str] = None,
    ) -> ItineraryVersion:
        max_ver = (
            self.db.query(func.max(ItineraryVersion.version_number))
            .filter(ItineraryVersion.trip_id == trip.id)
            .scalar()
        ) or 0
        next_ver_num = int(max_ver) + 1

        if set_active and trip.active_version_id:
            old_active = self.db.get(ItineraryVersion, trip.active_version_id)
            if old_active and old_active.status == "approved":
                old_active.status = "superseded"

        total_cost = Decimal("0.00")
        for day_spec in day_specs:
            for item_spec in day_spec["items"]:
                total_cost += Decimal(str(round(float(item_spec.get("estimated_cost_inr", 0.0)), 2)))

        version = ItineraryVersion(
            trip_id=trip.id,
            version_number=next_ver_num,
            parent_version_id=parent_version_id or trip.active_version_id,
            status=status,
            change_summary=change_summary,
            created_by_agent=created_by_agent,
            total_estimated_cost_inr=total_cost,
            is_locked=False,
        )
        self.db.add(version)
        self.db.flush()

        budget = self.db.query(Budget).filter(Budget.trip_id == trip.id).first()

        # Clear previous estimated expenses only if this version becomes active
        if set_active and budget is not None:
            self.db.query(Expense).filter(
                Expense.trip_id == trip.id,
                Expense.expense_type == "estimated",
            ).delete()

        for day_spec in day_specs:
            day_row = ItineraryDay(
                trip_id=trip.id,
                version_id=version.id,
                day_number=day_spec["day_number"],
                date=day_spec["date"],
                theme=day_spec.get("theme"),
                notes=day_spec.get("notes"),
            )
            self.db.add(day_row)
            self.db.flush()

            for sort_idx, item_spec in enumerate(day_spec["items"]):
                cost_dec = Decimal(str(round(float(item_spec.get("estimated_cost_inr", 0.0)), 2)))
                item = ItineraryItem(
                    trip_id=trip.id,
                    version_id=version.id,
                    itinerary_day_id=day_row.id,
                    activity_id=item_spec.get("activity_id"),
                    place_id=item_spec.get("place_id"),
                    title=item_spec["title"],
                    item_type=item_spec.get("item_type", "activity"),
                    start_time=item_spec["start_time"],
                    end_time=item_spec["end_time"],
                    sort_order=sort_idx,
                    travel_time_minutes=int(item_spec.get("travel_time_minutes", 0)),
                    estimated_cost_inr=cost_dec,
                    status=item_spec.get("status", "scheduled"),
                    booking_status=item_spec.get("booking_status", "unbooked_plan"),
                    rationale=item_spec.get("rationale"),
                    is_synthetic=bool(item_spec.get("is_synthetic", True)),
                )
                self.db.add(item)
                self.db.flush()

                if set_active and budget is not None and cost_dec > 0:
                    exp_category = self._map_item_expense_category(item_spec)
                    self.db.add(
                        Expense(
                            trip_id=trip.id,
                            budget_id=budget.id,
                            itinerary_item_id=item.id,
                            category=exp_category,
                            description=item.title,
                            amount_inr=cost_dec,
                            expense_type="estimated",
                            is_synthetic=True,
                        )
                    )

        if set_active:
            trip.active_version_id = version.id
            trip.status = "planned"
            if budget is not None:
                budget.estimated_total_inr = total_cost

        self.db.flush()
        self._audit(
            user_id=trip.user_id,
            trip_id=trip.id,
            actor_type="agent",
            actor_name=created_by_agent,
            action="create_itinerary_version",
            entity_type="itinerary_versions",
            entity_id=version.id,
            source_label="synthetic_dubai_catalog",
            evidence={
                "version_number": version.version_number,
                "status": version.status,
                "total_estimated_cost_inr": float(total_cost),
            },
            after_state={"version_id": version.id, "active_version_id": trip.active_version_id},
        )
        return version

    @staticmethod
    def _map_item_expense_category(item_spec: Dict[str, Any]) -> str:
        item_type = item_spec.get("item_type", "activity")
        act_cat = (item_spec.get("activity_category") or "").lower()
        if item_type == "flight":
            return "flights"
        if item_type == "hotel":
            return "accommodation"
        if item_type == "transit":
            return "transport"
        if item_type == "meal" or act_cat == "food":
            return "food"
        if act_cat == "shopping":
            return "shopping"
        return "activities"

    def add_item_to_version(
        self,
        trip: Trip,
        version: ItineraryVersion,
        payload: ItineraryItemCreate,
    ) -> ItineraryItem:
        day_row = (
            self.db.query(ItineraryDay)
            .filter(
                ItineraryDay.version_id == version.id,
                ItineraryDay.day_number == payload.day_number,
            )
            .first()
        )
        if day_row is None:
            raise ValueError(f"Day {payload.day_number} does not exist in version v{version.version_number}.")

        max_sort = (
            self.db.query(func.max(ItineraryItem.sort_order))
            .filter(ItineraryItem.itinerary_day_id == day_row.id)
            .scalar()
        )
        next_sort = int(max_sort) + 1 if max_sort is not None else 0

        item = ItineraryItem(
            trip_id=trip.id,
            version_id=version.id,
            itinerary_day_id=day_row.id,
            activity_id=payload.activity_id,
            place_id=payload.place_id,
            title=payload.title.strip(),
            item_type=payload.item_type,
            start_time=payload.start_time,
            end_time=payload.end_time,
            sort_order=next_sort,
            travel_time_minutes=payload.travel_time_minutes,
            estimated_cost_inr=Decimal(str(round(payload.estimated_cost_inr, 2))),
            status="scheduled",
            booking_status="unbooked_plan",
            rationale=payload.rationale or "Added manually by traveller.",
            is_synthetic=True,
        )
        self.db.add(item)
        self.db.flush()

        # Recalculate version total cost
        version_total = (
            self.db.query(func.sum(ItineraryItem.estimated_cost_inr))
            .filter(
                ItineraryItem.version_id == version.id,
                ItineraryItem.status != "cancelled",
            )
            .scalar()
        ) or Decimal("0.00")
        version.total_estimated_cost_inr = version_total
        if trip.active_version_id == version.id:
            budget = self.db.query(Budget).filter(Budget.trip_id == trip.id).first()
            if budget:
                budget.estimated_total_inr = version_total

        self._audit(
            user_id=trip.user_id,
            trip_id=trip.id,
            actor_type="user",
            actor_name="traveller",
            action="add_itinerary_item",
            entity_type="itinerary_items",
            entity_id=item.id,
            source_label="user_input",
            evidence={"day_number": payload.day_number, "time": f"{payload.start_time}-{payload.end_time}"},
            after_state={"title": item.title, "estimated_cost_inr": float(item.estimated_cost_inr)},
        )
        return item

    def update_item(self, trip: Trip, item: ItineraryItem, payload: ItineraryItemUpdate) -> ItineraryItem:
        before = {
            "start_time": item.start_time,
            "end_time": item.end_time,
            "status": item.status,
        }
        if payload.start_time is not None:
            item.start_time = payload.start_time
        if payload.end_time is not None:
            item.end_time = payload.end_time
        if payload.status is not None:
            item.status = payload.status
        if payload.rationale is not None:
            item.rationale = payload.rationale
        self.db.flush()

        self._audit(
            user_id=trip.user_id,
            trip_id=trip.id,
            actor_type="user",
            actor_name="traveller",
            action="update_itinerary_item",
            entity_type="itinerary_items",
            entity_id=item.id,
            source_label="user_input",
            evidence={"item_id": item.id},
            before_state=before,
            after_state={
                "start_time": item.start_time,
                "end_time": item.end_time,
                "status": item.status,
            },
        )
        return item


def evaluate_version_conflicts(db: Session, trip: Trip, version_id: str) -> List[ScheduleConflict]:
    rows = (
        db.query(ItineraryItem, ItineraryDay, Activity)
        .join(ItineraryDay, ItineraryItem.itinerary_day_id == ItineraryDay.id)
        .outerjoin(Activity, ItineraryItem.activity_id == Activity.id)
        .filter(ItineraryItem.version_id == version_id)
        .order_by(ItineraryDay.day_number.asc(), ItineraryItem.start_time.asc(), ItineraryItem.sort_order.asc())
        .all()
    )
    items_meta = []
    for item, day, activity in rows:
        items_meta.append(
            {
                "id": item.id,
                "day_number": day.day_number,
                "title": item.title,
                "start_time": item.start_time,
                "end_time": item.end_time,
                "sort_order": item.sort_order,
                "travel_time_minutes": item.travel_time_minutes,
                "estimated_cost_inr": float(item.estimated_cost_inr),
                "status": item.status,
                "open_time": activity.open_time if activity else None,
                "close_time": activity.close_time if activity else None,
            }
        )
    return detect_schedule_conflicts(
        items_with_meta=items_meta,
        budget_limit_inr=float(trip.budget_limit_inr),
    )


class TripPlanningAgent:
    """Agent 2: Generates multi-day constraint-aware itineraries using NetworkX and OR-Tools."""

    name = "trip_planning_agent"

    def __init__(self, db: Session, model_provider: Optional[BaseModelProvider] = None):
        self.db = db
        self.tools = TripToolBox(db)
        settings = get_settings()
        self.provider = model_provider or get_model_provider(settings.model_provider)

    def generate_itinerary(
        self,
        trip: Trip,
        *,
        change_summary: str = "Initial autonomous multi-day itinerary",
    ) -> tuple[ItineraryVersion, AgentResponse]:
        # Ensure synthetic catalog exists for Dubai demo
        if trip.destination_id == DUBAI_DESTINATION_ID:
            seed_synthetic_dubai_catalog(self.db)

        places = self.db.query(Place).filter(Place.destination_id == trip.destination_id).all()
        activities = self.db.query(Activity).filter(Activity.destination_id == trip.destination_id).all()
        places_by_id = {p.id: p for p in places}

        prefs = (
            self.db.query(TravellerPreference)
            .filter(
                TravellerPreference.user_id == trip.user_id,
                TravellerPreference.is_active.is_(True),
            )
            .all()
        )
        preferred_categories: set[str] = set()
        prefer_indoor_midday = False
        max_per_day = 3

        for pref in prefs:
            if pref.category == "interest":
                preferred_categories.add(pref.key.lower())
            elif pref.category == "pace" and pref.key == "indoor_midday_preference":
                prefer_indoor_midday = True
            elif pref.category == "pace" and pref.key == "daily_pace":
                pace_val = str(pref.value_json.get("pace", "balanced"))
                if pace_val == "relaxed":
                    max_per_day = 2
                elif pace_val == "packed":
                    max_per_day = 4

        if not preferred_categories:
            preferred_categories = {"technology", "sightseeing", "food", "shopping"}

        graph = build_place_graph(places)

        # Synthetic flight + stay anchor calculations scaled reasonably to trip budget
        budget_total = float(trip.budget_limit_inr)
        nights = max(1, trip.duration_days - 1)
        if budget_total >= 45000:
            outbound_flight_cost = 12500.0
            return_flight_cost = 12500.0 if trip.duration_days >= 2 else 0.0
            hotel_cost = round(3800.0 * nights, 2)
        else:
            outbound_flight_cost = round(budget_total * 0.25, 2)
            return_flight_cost = round(budget_total * 0.20, 2) if trip.duration_days >= 2 else 0.0
            hotel_cost = round(budget_total * 0.25, 2)

        fixed_anchor_cost = outbound_flight_cost + return_flight_cost + hotel_cost
        activity_budget = max(3500.0, budget_total - fixed_anchor_cost)

        hotel_place = next((p for p in places if p.category == "hotel"), None)
        airport_place = next((p for p in places if p.category == "airport"), None)

        scheduled_by_day, solver_warnings = optimize_multiday_schedule(
            activities=activities,
            places_by_id=places_by_id,
            graph=graph,
            duration_days=trip.duration_days,
            activity_budget_inr=activity_budget,
            preferred_categories=preferred_categories,
            prefer_indoor_midday=prefer_indoor_midday,
            max_activities_per_day=max_per_day,
            anchor_place_id=hotel_place.id if hotel_place else None,
        )

        self.provider.generate(
            ModelCompletionRequest(
                task_name="generate_multiday_itinerary",
                structured_context={
                    "trip_id": trip.id,
                    "duration_days": trip.duration_days,
                    "interests": sorted(preferred_categories),
                },
            )
        )

        day_themes = [
            "Arrival, Downtown Check-in & Future Tech",
            "Skyline Landmarks & Immersive Experiences",
            "Old Dubai Heritage & Creek Culinary Walk",
            "Innovation Hubs & Curated Shopping",
            "Waterfront Highlights & Departure",
        ]

        day_specs: List[Dict[str, Any]] = []
        route_totals = {"total_transit_minutes": 0, "total_distance_km": 0.0}

        for d in range(1, trip.duration_days + 1):
            curr_date = trip.start_date + timedelta(days=d - 1)
            items: List[Dict[str, Any]] = []

            if d == 1:
                items.append(
                    {
                        "title": "Synthetic Arrival Flight SYN-EK501 (to DXB)",
                        "item_type": "flight",
                        "place_id": airport_place.id if airport_place else None,
                        "start_time": "08:30",
                        "end_time": "09:45",
                        "travel_time_minutes": 0,
                        "estimated_cost_inr": outbound_flight_cost,
                        "booking_status": "unbooked_plan",
                        "is_synthetic": True,
                        "rationale": "Synthetic outbound flight anchor (unbooked plan — no live airline booking made).",
                    }
                )
                items.append(
                    {
                        "title": hotel_place.name if hotel_place else "Downtown Dubai Stay Check-in",
                        "item_type": "hotel",
                        "place_id": hotel_place.id if hotel_place else None,
                        "start_time": "10:30",
                        "end_time": "11:30",
                        "travel_time_minutes": 25,
                        "estimated_cost_inr": hotel_cost,
                        "booking_status": "unbooked_plan",
                        "is_synthetic": True,
                        "rationale": f"Synthetic stay anchor covering {nights} night(s) near Downtown metro.",
                    }
                )

            day_place_ids: List[str] = []
            if hotel_place:
                day_place_ids.append(hotel_place.id)

            for stop in scheduled_by_day.get(d, []):
                day_place_ids.append(stop.activity.place_id)
                items.append(
                    {
                        "activity_id": stop.activity.id,
                        "place_id": stop.activity.place_id,
                        "activity_category": stop.activity.category,
                        "title": stop.activity.title,
                        "item_type": "meal" if stop.activity.category == "food" else "activity",
                        "start_time": stop.start_time,
                        "end_time": stop.end_time,
                        "travel_time_minutes": stop.travel_time_minutes,
                        "estimated_cost_inr": float(stop.activity.estimated_cost_inr),
                        "booking_status": "unbooked_plan",
                        "is_synthetic": True,
                        "rationale": stop.rationale,
                    }
                )

            if d == trip.duration_days and trip.duration_days >= 2:
                items.append(
                    {
                        "title": "Synthetic Return Flight SYN-EK502 (DXB Departure)",
                        "item_type": "flight",
                        "place_id": airport_place.id if airport_place else None,
                        "start_time": "20:00",
                        "end_time": "22:00",
                        "travel_time_minutes": 30,
                        "estimated_cost_inr": return_flight_cost,
                        "booking_status": "unbooked_plan",
                        "is_synthetic": True,
                        "rationale": "Synthetic return flight anchor allowing airport transfer buffer after Day 5 activities.",
                    }
                )
                if airport_place:
                    day_place_ids.append(airport_place.id)

            day_route = compute_route_summary(graph, day_place_ids)
            route_totals["total_transit_minutes"] += int(day_route["total_transit_minutes"])
            route_totals["total_distance_km"] = round(
                route_totals["total_distance_km"] + day_route["total_distance_km"], 2
            )

            items.sort(key=lambda it: parse_hhmm_to_minutes(it["start_time"]))
            day_specs.append(
                {
                    "day_number": d,
                    "date": curr_date,
                    "theme": day_themes[(d - 1) % len(day_themes)],
                    "notes": f"Estimated transit: {int(day_route['total_transit_minutes'])} min ({day_route['total_distance_km']} km).",
                    "items": items,
                }
            )

        version = self.tools.save_itinerary_version(
            trip=trip,
            day_specs=day_specs,
            change_summary=change_summary,
            created_by_agent=self.name,
            status="approved",
            set_active=True,
        )
        self.db.commit()

        conflicts = evaluate_version_conflicts(self.db, trip, version.id)
        warnings = list(solver_warnings)
        if conflicts:
            warnings.extend([c.message for c in conflicts])
        warnings.append(
            "All flight schedules, stay prices, and venue costs are synthetic estimates; no real bookings were made."
        )

        response = AgentResponse(
            agent_name=self.name,
            status="partial" if conflicts else "success",
            result={
                "trip_id": trip.id,
                "version_id": version.id,
                "version_number": version.version_number,
                "total_estimated_cost_inr": float(version.total_estimated_cost_inr),
                "conflict_count": len(conflicts),
                "route_metrics": route_totals,
            },
            evidence=[
                EvidenceItem(
                    source="networkx_ortools_planner",
                    detail=(
                        f"Generated {trip.duration_days}-day itinerary v{version.version_number} "
                        f"aligned with interests ({', '.join(sorted(preferred_categories))}) "
                        f"and ₹{budget_total:,.0f} budget."
                    ),
                    is_synthetic=True,
                )
            ],
            warnings=warnings,
            confidence=0.92 if not conflicts else 0.72,
            requires_approval=False,
            next_action="inspect_itinerary_or_budget",
        )
        return version, response
