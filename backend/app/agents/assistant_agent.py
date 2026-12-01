"""Agent 6: Personal Travel Assistant Agent for schedules, packing lists, checklists, reminders & summaries."""

from datetime import timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Activity, AuditLog, Budget, Destination, ItineraryDay, ItineraryItem, TravellerPreference, Trip
from app.providers.base import BaseModelProvider, ModelCompletionRequest, get_model_provider
from app.schemas.agent import AgentResponse, EvidenceItem


class PersonalTravelAssistantAgent:
    """Agent 6: Produces traveller-facing daily schedules, packing lists, checklists, and reminders."""

    name = "personal_travel_assistant_agent"

    def __init__(self, db: Session, model_provider: Optional[BaseModelProvider] = None):
        self.db = db
        settings = get_settings()
        self.provider = model_provider or get_model_provider(settings.model_provider)

    def generate_briefing(self, trip: Trip) -> tuple[Dict[str, Any], AgentResponse]:
        dest = self.db.get(Destination, trip.destination_id)
        budget = self.db.query(Budget).filter(Budget.trip_id == trip.id).first()
        prefs = (
            self.db.query(TravellerPreference)
            .filter(TravellerPreference.user_id == trip.user_id, TravellerPreference.is_active.is_(True))
            .all()
        )

        days_data: List[Dict[str, Any]] = []
        has_outdoor = False
        has_flight = False
        has_tech = False
        total_items = 0

        if trip.active_version_id:
            day_rows = (
                self.db.query(ItineraryDay)
                .filter(ItineraryDay.version_id == trip.active_version_id)
                .order_by(ItineraryDay.day_number.asc())
                .all()
            )
            for day_row in day_rows:
                items = (
                    self.db.query(ItineraryItem, Activity)
                    .outerjoin(Activity, ItineraryItem.activity_id == Activity.id)
                    .filter(
                        ItineraryItem.itinerary_day_id == day_row.id,
                        ItineraryItem.status != "cancelled",
                    )
                    .order_by(ItineraryItem.start_time.asc(), ItineraryItem.sort_order.asc())
                    .all()
                )
                schedule_lines = []
                for item, act in items:
                    total_items += 1
                    if item.item_type == "flight":
                        has_flight = True
                    if act and not act.indoor:
                        has_outdoor = True
                    if act and act.category == "technology":
                        has_tech = True
                    schedule_lines.append(
                        {
                            "time": f"{item.start_time}–{item.end_time}",
                            "title": item.title,
                            "type": item.item_type,
                            "status": item.status,
                            "estimated_cost_inr": float(item.estimated_cost_inr),
                        }
                    )
                days_data.append(
                    {
                        "day_number": day_row.day_number,
                        "date": day_row.date.isoformat(),
                        "theme": day_row.theme or "Day Schedule",
                        "headline": (
                            f"{len(schedule_lines)} planned block(s)"
                            if schedule_lines
                            else "Open recovery / leisure day"
                        ),
                        "schedule": schedule_lines,
                    }
                )

        dest_name = dest.name if dest else "Destination"
        packing_list = [
            {
                "category": "Travel Documents",
                "items": [
                    "Passport (valid 6+ months)",
                    "Visa / entry authorization copy (verify official requirements before travel)",
                    "Digital & printed synthetic itinerary backup",
                ],
            },
            {
                "category": "Climate & Footwear",
                "items": [
                    f"Breathable light layers for {dest_name} daytime warmth",
                    "Light jacket or shawl for indoor air-conditioned malls & museums",
                    "Comfortable walking shoes for multi-stop city days",
                    *(["Sunglasses, hat, and SPF 50 sunscreen for outdoor Heritage/Marina walks"] if has_outdoor else []),
                ],
            },
            {
                "category": "Tech & Transit",
                "items": [
                    "Universal power adapter (Type G UK-style 3-pin for UAE)",
                    "Power bank & charging cables",
                    *(["Camera/phone storage cleared for Museum of the Future & AYA digital exhibits"] if has_tech else []),
                ],
            },
        ]

        checklist = [
            {"id": "chk-docs", "label": "Verify passport validity and entry visa status", "priority": "high"},
            {"id": "chk-bookings", "label": "Confirm real airline & hotel bookings (current plan uses synthetic placeholders)", "priority": "high"},
            {"id": "chk-transit", "label": "Load local metro Nol card or transit wallet on arrival", "priority": "medium"},
            {"id": "chk-roaming", "label": "Activate international eSIM or travel roaming pack", "priority": "medium"},
            {"id": "chk-budget", "label": f"Review ₹{float(trip.budget_limit_inr):,.0f} trip budget alerts before departure", "priority": "medium"},
        ]

        reminders = [
            {
                "when": (trip.start_date - timedelta(days=3)).isoformat(),
                "title": "72-Hour Pre-Trip Check",
                "detail": "Confirm real flight timings and museum time-slot tickets.",
            },
            {
                "when": (trip.start_date - timedelta(days=1)).isoformat(),
                "title": "Pack & Charge Electronics",
                "detail": "Pack Type-G adapter, power bank, and offline maps.",
            },
        ]
        if has_flight:
            reminders.append(
                {
                    "when": trip.start_date.isoformat(),
                    "title": "Airport Departure Buffer",
                    "detail": "Arrive 3 hours prior for international outbound flight SYN-EK501 (synthetic anchor).",
                }
            )

        est_total = float(budget.estimated_total_inr) if budget else 0.0
        act_total = float(budget.actual_spent_inr) if budget else 0.0
        summary = (
            f"{trip.duration_days}-day {dest_name} trip ({trip.start_date} to {trip.end_date}) for "
            f"{trip.traveller_count} traveller(s). {total_items} scheduled item(s) across "
            f"{len(days_data)} day(s); estimated cost ₹{est_total:,.0f} against ₹{float(trip.budget_limit_inr):,.0f} "
            f"budget (actual spent: ₹{act_total:,.0f})."
        )

        self.provider.generate(
            ModelCompletionRequest(
                task_name="generate_travel_assistant_briefing",
                structured_context={"trip_id": trip.id, "days": len(days_data)},
            )
        )

        self.db.add(
            AuditLog(
                user_id=trip.user_id,
                trip_id=trip.id,
                actor_type="agent",
                actor_name=self.name,
                action="generate_travel_briefing",
                entity_type="trips",
                entity_id=trip.id,
                source_label="assistant_briefing",
                evidence_json={"day_count": len(days_data), "pref_count": len(prefs)},
            )
        )
        self.db.flush()

        briefing = {
            "trip_id": trip.id,
            "trip_title": trip.title,
            "destination": dest_name,
            "summary": summary,
            "daily_schedules": days_data,
            "packing_list": packing_list,
            "checklist": checklist,
            "reminders": reminders,
            "is_synthetic": trip.is_synthetic,
        }

        response = AgentResponse(
            agent_name=self.name,
            status="success",
            result={
                "trip_id": trip.id,
                "day_count": len(days_data),
                "packing_category_count": len(packing_list),
                "checklist_count": len(checklist),
                "reminder_count": len(reminders),
            },
            evidence=[
                EvidenceItem(
                    source="itinerary_and_climate_rules",
                    detail=f"Built briefing from {total_items} itinerary stops and {len(prefs)} traveller preferences.",
                    is_synthetic=trip.is_synthetic,
                )
            ],
            warnings=[
                "Checklist includes verification of real airline/hotel bookings because stored anchors are synthetic."
            ],
            confidence=0.94,
            requires_approval=False,
            next_action="review_checklist_and_packing",
        )
        return briefing, response
