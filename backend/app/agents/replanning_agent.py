"""Agent 5: Itinerary Replanning Agent and approval-gated version transition tools."""

from copy import deepcopy
from datetime import timedelta
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.agents.planning_agent import TripToolBox, evaluate_version_conflicts
from app.core.config import get_settings
from app.models import (
    Activity,
    Approval,
    AuditLog,
    Budget,
    DisruptionCase,
    Expense,
    ItineraryDay,
    ItineraryItem,
    ItineraryVersion,
    Notification,
    Place,
    RecoveryOption,
    Trip,
)
from app.orchestrator.approval_manager import ApprovalManager
from app.planning.route_graph import build_place_graph, compute_route_summary
from app.planning.scheduler import minutes_to_hhmm, parse_hhmm_to_minutes
from app.providers.base import BaseModelProvider, ModelCompletionRequest, get_model_provider
from app.schemas.agent import AgentResponse, EvidenceItem


class ItineraryReplanningAgent:
    """Agent 5: Generates alternative schedules and requires approval before updating master itinerary."""

    name = "itinerary_replanning_agent"

    def __init__(self, db: Session, model_provider: Optional[BaseModelProvider] = None):
        self.db = db
        self.trip_tools = TripToolBox(db)
        self.approval_mgr = ApprovalManager(db)
        settings = get_settings()
        self.provider = model_provider or get_model_provider(settings.model_provider)

    def _snapshot_days(
        self,
        trip: Trip,
        version: ItineraryVersion,
    ) -> Tuple[List[Dict[str, Any]], int]:
        places = self.db.query(Place).filter(Place.destination_id == trip.destination_id).all()
        graph = build_place_graph(places)
        day_rows = (
            self.db.query(ItineraryDay)
            .filter(ItineraryDay.version_id == version.id)
            .order_by(ItineraryDay.day_number.asc())
            .all()
        )
        day_specs: List[Dict[str, Any]] = []
        total_transit = 0

        for day_row in day_rows:
            items = (
                self.db.query(ItineraryItem, Activity)
                .outerjoin(Activity, ItineraryItem.activity_id == Activity.id)
                .filter(ItineraryItem.itinerary_day_id == day_row.id)
                .order_by(ItineraryItem.start_time.asc(), ItineraryItem.sort_order.asc())
                .all()
            )
            item_specs: List[Dict[str, Any]] = []
            place_ids: List[str] = []
            for item, act in items:
                if item.place_id:
                    place_ids.append(item.place_id)
                total_transit += int(item.travel_time_minutes or 0)
                item_specs.append(
                    {
                        "orig_item_id": item.id,
                        "activity_id": item.activity_id,
                        "place_id": item.place_id,
                        "activity_category": act.category if act else None,
                        "title": item.title,
                        "item_type": item.item_type,
                        "start_time": item.start_time,
                        "end_time": item.end_time,
                        "travel_time_minutes": item.travel_time_minutes,
                        "estimated_cost_inr": float(item.estimated_cost_inr),
                        "status": item.status,
                        "booking_status": item.booking_status,
                        "rationale": item.rationale,
                        "is_synthetic": item.is_synthetic,
                    }
                )
            route = compute_route_summary(graph, place_ids)
            day_specs.append(
                {
                    "day_number": day_row.day_number,
                    "date": day_row.date,
                    "theme": day_row.theme,
                    "notes": f"Estimated transit: {int(route['total_transit_minutes'])} min ({route['total_distance_km']} km).",
                    "items": item_specs,
                }
            )
        return day_specs, total_transit

    def generate_recovery_options(
        self,
        trip: Trip,
        case: DisruptionCase,
    ) -> Tuple[List[RecoveryOption], AgentResponse]:
        if not trip.active_version_id:
            raise ValueError("Trip has no active itinerary version to replan from.")

        orig_version = self.db.get(ItineraryVersion, trip.active_version_id)
        assert orig_version is not None
        base_days, orig_transit = self._snapshot_days(trip, orig_version)
        affected_ids = set(case.affected_item_ids_json or [])

        self.provider.generate(
            ModelCompletionRequest(
                task_name="generate_itinerary_recovery_options",
                structured_context={
                    "trip_id": trip.id,
                    "case_id": case.id,
                    "affected_count": len(affected_ids),
                },
            )
        )

        # --- Option A: Rebook Next Synthetic Flight & Shift Affected Activities ---
        opt_a_days = deepcopy(base_days)
        opt_a_changes: List[Dict[str, Any]] = []
        moved_activities: List[Dict[str, Any]] = []

        for day in opt_a_days:
            kept_items: List[Dict[str, Any]] = []
            for item in day["items"]:
                if item["orig_item_id"] in affected_ids:
                    if item["item_type"] == "flight":
                        new_item = dict(item)
                        new_item["title"] = item["title"].replace("SYN-EK501", "SYN-EK509 (Rebooked)").replace(
                            "SYN-EK502", "SYN-EK510 (Rebooked)"
                        )
                        if "Rebooked" not in new_item["title"]:
                            new_item["title"] = f"{item['title']} [Rebooked Alternative]"
                        new_item["start_time"] = "15:15" if day["day_number"] == 1 else "21:00"
                        new_item["end_time"] = "16:30" if day["day_number"] == 1 else "23:00"
                        new_item["estimated_cost_inr"] = float(item["estimated_cost_inr"]) + 1800.0
                        new_item["status"] = "rescheduled"
                        new_item["rationale"] = (
                            "Synthetic rebooked flight option (+₹1,800 fare difference; unbooked until approved)."
                        )
                        kept_items.append(new_item)
                        opt_a_changes.append(
                            {
                                "day_number": day["day_number"],
                                "change_type": "rescheduled",
                                "title": new_item["title"],
                                "original_time": f"{item['start_time']}–{item['end_time']}",
                                "new_time": f"{new_item['start_time']}–{new_item['end_time']}",
                                "cost_delta_inr": 1800.0,
                            }
                        )
                    elif item["item_type"] == "hotel":
                        new_item = dict(item)
                        new_item["start_time"] = "17:15"
                        new_item["end_time"] = "18:00"
                        new_item["status"] = "rescheduled"
                        new_item["rationale"] = "Late check-in aligned with rebooked arrival."
                        kept_items.append(new_item)
                        opt_a_changes.append(
                            {
                                "day_number": day["day_number"],
                                "change_type": "rescheduled",
                                "title": new_item["title"],
                                "original_time": f"{item['start_time']}–{item['end_time']}",
                                "new_time": "17:15–18:00",
                                "cost_delta_inr": 0.0,
                            }
                        )
                    else:
                        moved_activities.append((day["day_number"], item))
                else:
                    kept_items.append(item)
            day["items"] = kept_items

        # Re-slot moved activities into open evening or later days without overlap
        for orig_day_num, act_item in moved_activities:
            placed = False
            for candidate_day in opt_a_days:
                if candidate_day["day_number"] < orig_day_num:
                    continue
                if candidate_day["day_number"] == trip.duration_days and trip.duration_days > 1:
                    continue
                existing = sorted(
                    candidate_day["items"],
                    key=lambda x: parse_hhmm_to_minutes(x["start_time"]),
                )
                duration = max(
                    60,
                    parse_hhmm_to_minutes(act_item["end_time"])
                    - parse_hhmm_to_minutes(act_item["start_time"]),
                )
                last_end = (
                    parse_hhmm_to_minutes(existing[-1]["end_time"]) if existing else 10 * 60
                )
                new_start = max(last_end + 25, 18 * 60 + 15 if candidate_day["day_number"] == 1 else 10 * 60)
                new_end = new_start + duration
                if new_end <= 22 * 60 + 30:
                    shifted = dict(act_item)
                    shifted["start_time"] = minutes_to_hhmm(new_start)
                    shifted["end_time"] = minutes_to_hhmm(new_end)
                    shifted["status"] = "rescheduled"
                    shifted["rationale"] = (
                        f"Rescheduled from Day {orig_day_num} to avoid disruption conflict."
                    )
                    candidate_day["items"].append(shifted)
                    candidate_day["items"].sort(key=lambda x: parse_hhmm_to_minutes(x["start_time"]))
                    opt_a_changes.append(
                        {
                            "day_number": candidate_day["day_number"],
                            "change_type": "rescheduled",
                            "title": shifted["title"],
                            "original_time": f"Day {orig_day_num} {act_item['start_time']}–{act_item['end_time']}",
                            "new_time": f"Day {candidate_day['day_number']} {shifted['start_time']}–{shifted['end_time']}",
                            "cost_delta_inr": 0.0,
                        }
                    )
                    placed = True
                    break
            if not placed:
                opt_a_changes.append(
                    {
                        "day_number": orig_day_num,
                        "change_type": "removed",
                        "title": act_item["title"],
                        "original_time": f"{act_item['start_time']}–{act_item['end_time']}",
                        "new_time": "Removed",
                        "cost_delta_inr": -float(act_item["estimated_cost_inr"]),
                    }
                )

        # Clean transient orig_item_id keys before saving
        for d in opt_a_days:
            for it in d["items"]:
                it.pop("orig_item_id", None)

        ver_a = self.trip_tools.save_itinerary_version(
            trip=trip,
            day_specs=opt_a_days,
            change_summary="Proposed Recovery Option A: Synthetic flight rebook + activity shift",
            created_by_agent=self.name,
            status="proposed",
            set_active=False,
            parent_version_id=orig_version.id,
        )

        # --- Option B: Cost-Saving Recovery (Trim Impacted Activity & Keep Budget Tight) ---
        opt_b_days = deepcopy(base_days)
        opt_b_changes: List[Dict[str, Any]] = []
        for day in opt_b_days:
            kept_b: List[Dict[str, Any]] = []
            for item in day["items"]:
                if item["orig_item_id"] in affected_ids:
                    if item["item_type"] == "flight":
                        new_item = dict(item)
                        new_item["title"] = f"{item['title']} [Standard Economy Rebook]"
                        new_item["start_time"] = "16:30" if day["day_number"] == 1 else "21:30"
                        new_item["end_time"] = "17:45" if day["day_number"] == 1 else "23:30"
                        new_item["status"] = "rescheduled"
                        new_item["rationale"] = "Standard carrier rebooking at ₹0 extra fare (synthetic)."
                        kept_b.append(new_item)
                        opt_b_changes.append(
                            {
                                "day_number": day["day_number"],
                                "change_type": "rescheduled",
                                "title": new_item["title"],
                                "original_time": f"{item['start_time']}–{item['end_time']}",
                                "new_time": f"{new_item['start_time']}–{new_item['end_time']}",
                                "cost_delta_inr": 0.0,
                            }
                        )
                    elif item["item_type"] == "hotel":
                        new_item = dict(item)
                        new_item["start_time"] = "18:30"
                        new_item["end_time"] = "19:15"
                        new_item["status"] = "rescheduled"
                        kept_b.append(new_item)
                        opt_b_changes.append(
                            {
                                "day_number": day["day_number"],
                                "change_type": "rescheduled",
                                "title": new_item["title"],
                                "original_time": f"{item['start_time']}–{item['end_time']}",
                                "new_time": "18:30–19:15",
                                "cost_delta_inr": 0.0,
                            }
                        )
                    else:
                        opt_b_changes.append(
                            {
                                "day_number": day["day_number"],
                                "change_type": "removed",
                                "title": item["title"],
                                "original_time": f"{item['start_time']}–{item['end_time']}",
                                "new_time": "Cancelled (cost saved)",
                                "cost_delta_inr": -float(item["estimated_cost_inr"]),
                            }
                        )
                else:
                    kept_b.append(item)
            day["items"] = kept_b
            for it in day["items"]:
                it.pop("orig_item_id", None)

        ver_b = self.trip_tools.save_itinerary_version(
            trip=trip,
            day_specs=opt_b_days,
            change_summary="Proposed Recovery Option B: Economy rebook + drop impacted activity for savings",
            created_by_agent=self.name,
            status="proposed",
            set_active=False,
            parent_version_id=orig_version.id,
        )

        # Compute deltas & create RecoveryOption + Approval records
        orig_cost = float(orig_version.total_estimated_cost_inr)
        options_specs = [
            {
                "version": ver_a,
                "title": "Rebook Next Flight & Preserve Activities",
                "strategy": "rebook_next_flight",
                "description": (
                    "Switches to next available synthetic flight and shifts impacted activities to open "
                    "slots so no sightseeing highlights are lost."
                ),
                "changes": opt_a_changes,
                "time_delta": 20,
                "confidence": 0.89,
                "recommended": True,
            },
            {
                "version": ver_b,
                "title": "Budget-Protected Recovery (Drop Impacted Stop)",
                "strategy": "compress_schedule",
                "description": (
                    "Rebooks at zero fare difference and cancels the impacted stop to reduce overall "
                    "trip expenditure and keep a relaxed evening."
                ),
                "changes": opt_b_changes,
                "time_delta": -15,
                "confidence": 0.84,
                "recommended": False,
            },
        ]

        created_options: List[RecoveryOption] = []
        for spec in options_specs:
            prop_ver = spec["version"]
            prop_cost = float(prop_ver.total_estimated_cost_inr)
            cost_delta = round(prop_cost - orig_cost, 2)
            diff_payload = {
                "original_version_id": orig_version.id,
                "original_version_number": orig_version.version_number,
                "proposed_version_id": prop_ver.id,
                "proposed_version_number": prop_ver.version_number,
                "original_cost_inr": orig_cost,
                "proposed_cost_inr": prop_cost,
                "cost_delta_inr": cost_delta,
                "original_transit_minutes": orig_transit,
                "estimated_time_delta_minutes": spec["time_delta"],
                "changes": spec["changes"],
                "is_synthetic": True,
            }

            opt = RecoveryOption(
                disruption_case_id=case.id,
                trip_id=trip.id,
                proposed_version_id=prop_ver.id,
                title=spec["title"],
                strategy=spec["strategy"],
                description=spec["description"],
                estimated_cost_delta_inr=Decimal(str(cost_delta)),
                estimated_time_delta_minutes=spec["time_delta"],
                comparison_diff_json=diff_payload,
                confidence=spec["confidence"],
                is_recommended=spec["recommended"],
                is_synthetic=True,
                status="proposed",
            )
            self.db.add(opt)
            self.db.flush()

            self.approval_mgr.request_approval(
                trip=trip,
                action_type="itinerary_replan",
                title=f"Approve v{prop_ver.version_number}: {spec['title']}",
                description=(
                    f"{spec['description']} (Cost delta: ₹{cost_delta:+,.0f}; "
                    f"original v{orig_version.version_number} remains preserved.)"
                ),
                requested_by_agent=self.name,
                disruption_case_id=case.id,
                recovery_option_id=opt.id,
                proposed_version_id=prop_ver.id,
                payload={"strategy": spec["strategy"], "cost_delta_inr": cost_delta},
            )
            created_options.append(opt)

        case.status = "pending_approval"
        self.db.commit()

        conflicts_a = evaluate_version_conflicts(self.db, trip, ver_a.id)
        warnings = [
            "Master itinerary has NOT been modified. Traveller approval is required before activating a revised version."
        ]
        if conflicts_a:
            warnings.append(f"Option A flagged {len(conflicts_a)} minor schedule check(s) to review.")

        resp = AgentResponse(
            agent_name=self.name,
            status="awaiting_approval",
            result={
                "disruption_case_id": case.id,
                "option_ids": [o.id for o in created_options],
                "proposed_version_ids": [o.proposed_version_id for o in created_options],
                "original_version_id": orig_version.id,
            },
            evidence=[
                EvidenceItem(
                    source="itinerary_replanning_comparison",
                    detail=(
                        f"Generated {len(created_options)} alternative itinerary versions "
                        f"(v{ver_a.version_number}, v{ver_b.version_number}) compared against v{orig_version.version_number}."
                    ),
                    is_synthetic=True,
                )
            ],
            warnings=warnings,
            confidence=0.88,
            requires_approval=True,
            next_action="approve_or_reject_recovery_option",
        )
        return created_options, resp

    def apply_approval_decision(
        self,
        approval: Approval,
        *,
        decision: str,
        decision_note: Optional[str] = None,
    ) -> Approval:
        self.approval_mgr.mark_decision(approval, decision=decision, decision_note=decision_note)
        trip = self.db.get(Trip, approval.trip_id)
        assert trip is not None

        if decision == "approved":
            # Supersede previous active version (never delete or overwrite it!)
            if trip.active_version_id and trip.active_version_id != approval.proposed_version_id:
                old_ver = self.db.get(ItineraryVersion, trip.active_version_id)
                if old_ver:
                    old_ver.status = "superseded"

            if approval.proposed_version_id:
                prop_ver = self.db.get(ItineraryVersion, approval.proposed_version_id)
                if prop_ver:
                    prop_ver.status = "approved"
                    trip.active_version_id = prop_ver.id
                    trip.status = "planned"

                    # Sync estimated expenses to match approved version
                    budget = self.db.query(Budget).filter(Budget.trip_id == trip.id).first()
                    if budget:
                        self.db.query(Expense).filter(
                            Expense.trip_id == trip.id,
                            Expense.expense_type == "estimated",
                        ).delete()
                        items = (
                            self.db.query(ItineraryItem, Activity)
                            .outerjoin(Activity, ItineraryItem.activity_id == Activity.id)
                            .filter(
                                ItineraryItem.version_id == prop_ver.id,
                                ItineraryItem.status != "cancelled",
                            )
                            .all()
                        )
                        for it, act in items:
                            if it.estimated_cost_inr > 0:
                                cat = self.trip_tools._map_item_expense_category(
                                    {
                                        "item_type": it.item_type,
                                        "activity_category": act.category if act else None,
                                    }
                                )
                                self.db.add(
                                    Expense(
                                        trip_id=trip.id,
                                        budget_id=budget.id,
                                        itinerary_item_id=it.id,
                                        category=cat,
                                        description=it.title,
                                        amount_inr=it.estimated_cost_inr,
                                        expense_type="estimated",
                                        is_synthetic=True,
                                    )
                                )
                        budget.estimated_total_inr = prop_ver.total_estimated_cost_inr

            if approval.recovery_option_id:
                opt = self.db.get(RecoveryOption, approval.recovery_option_id)
                if opt:
                    opt.status = "approved"
                    # Reject sibling options & pending approvals on same disruption case
                    siblings = (
                        self.db.query(RecoveryOption)
                        .filter(
                            RecoveryOption.disruption_case_id == opt.disruption_case_id,
                            RecoveryOption.id != opt.id,
                        )
                        .all()
                    )
                    for sib in siblings:
                        if sib.status == "proposed":
                            sib.status = "rejected"
                        if sib.proposed_version_id:
                            sib_ver = self.db.get(ItineraryVersion, sib.proposed_version_id)
                            if sib_ver and sib_ver.status == "proposed":
                                sib_ver.status = "rejected"
                        sib_app = (
                            self.db.query(Approval)
                            .filter(
                                Approval.recovery_option_id == sib.id,
                                Approval.status == "pending",
                            )
                            .first()
                        )
                        if sib_app:
                            sib_app.status = "rejected"
                            sib_app.decision_note = "Superseded by another approved recovery option."

            if approval.disruption_case_id:
                case = self.db.get(DisruptionCase, approval.disruption_case_id)
                if case:
                    case.status = "resolved"

            self.db.add(
                Notification(
                    user_id=trip.user_id,
                    trip_id=trip.id,
                    category="approval",
                    severity="info",
                    title="Revised Itinerary Approved",
                    message=f"Updated active itinerary for {trip.title}. Previous version preserved in history.",
                    action_url="/itinerary",
                )
            )
        else:
            # Rejected: keep original master itinerary untouched!
            if approval.recovery_option_id:
                opt = self.db.get(RecoveryOption, approval.recovery_option_id)
                if opt:
                    opt.status = "rejected"
            if approval.proposed_version_id:
                prop_ver = self.db.get(ItineraryVersion, approval.proposed_version_id)
                if prop_ver and prop_ver.status == "proposed":
                    prop_ver.status = "rejected"

            # If no pending approvals remain for this disruption case, mark dismissed/detected
            if approval.disruption_case_id:
                remaining_pending = (
                    self.db.query(Approval)
                    .filter(
                        Approval.disruption_case_id == approval.disruption_case_id,
                        Approval.status == "pending",
                    )
                    .count()
                )
                if remaining_pending == 0:
                    case = self.db.get(DisruptionCase, approval.disruption_case_id)
                    if case and case.status == "pending_approval":
                        case.status = "detected"

        self.db.commit()
        self.db.refresh(approval)
        return approval
