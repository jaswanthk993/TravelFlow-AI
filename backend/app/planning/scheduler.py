"""Constraint-based multi-day itinerary optimizer (OR-Tools) and conflict detector."""

from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

import networkx as nx
from ortools.sat.python import cp_model

from app.models import Activity, Place
from app.planning.route_graph import get_transit_minutes, order_places_for_day


def parse_hhmm_to_minutes(hhmm: Optional[str], default: int = 540) -> int:
    if not hhmm or ":" not in hhmm:
        return default
    parts = hhmm.strip().split(":")
    try:
        hours = int(parts[0])
        mins = int(parts[1])
        return hours * 60 + mins
    except ValueError:
        return default


def minutes_to_hhmm(minutes: int) -> str:
    clamped = max(0, min(23 * 60 + 59, minutes))
    return f"{clamped // 60:02d}:{clamped % 60:02d}"


@dataclass
class ScheduledStop:
    day_number: int
    activity: Activity
    place: Optional[Place]
    start_time: str
    end_time: str
    travel_time_minutes: int
    rationale: str


@dataclass
class ScheduleConflict:
    conflict_type: str
    severity: str
    day_number: Optional[int]
    item_ids: List[str]
    message: str


def score_activity(
    activity: Activity,
    preferred_categories: set[str],
    prefer_indoor_midday: bool,
) -> int:
    """Compute integer preference utility score for OR-Tools maximization."""
    score = 20
    if activity.category.lower() in preferred_categories:
        score += 45
    if prefer_indoor_midday and activity.indoor:
        score += 12
    # Slight boost for lower-cost / high-value items so budget stretches nicely
    if float(activity.estimated_cost_inr) <= 2500:
        score += 6
    return score


def optimize_multiday_schedule(
    *,
    activities: Sequence[Activity],
    places_by_id: Dict[str, Place],
    graph: nx.Graph,
    duration_days: int,
    activity_budget_inr: float,
    preferred_categories: set[str],
    prefer_indoor_midday: bool = False,
    max_activities_per_day: int = 3,
    anchor_place_id: Optional[str] = None,
) -> Tuple[Dict[int, List[ScheduledStop]], List[str]]:
    """Use OR-Tools CP-SAT to select and assign activities across days respecting constraints."""
    warnings: List[str] = []
    if not activities or duration_days <= 0:
        return {d: [] for d in range(1, duration_days + 1)}, ["No activities available for scheduling."]

    # Daily available activity minutes (accounting for Day 1 arrival & final day departure)
    day_capacities: Dict[int, int] = {}
    day_windows: Dict[int, Tuple[int, int]] = {}
    for d in range(1, duration_days + 1):
        if d == 1:
            day_windows[d] = (12 * 60 + 30, 21 * 60 + 30)  # post-arrival & hotel check-in
            day_capacities[d] = 360
        elif d == duration_days and duration_days > 1:
            day_windows[d] = (9 * 60 + 30, 17 * 60 + 30)  # pre-airport buffer
            day_capacities[d] = 330
        else:
            day_windows[d] = (9 * 60 + 30, 21 * 60 + 30)
            day_capacities[d] = 480

    model = cp_model.CpModel()
    num_acts = len(activities)
    days = list(range(1, duration_days + 1))

    # x[i, d] = 1 if activity i is scheduled on day d
    x = {
        (i, d): model.NewBoolVar(f"act_{i}_day_{d}")
        for i in range(num_acts)
        for d in days
    }

    # Each activity scheduled at most once across the trip
    for i in range(num_acts):
        model.Add(sum(x[(i, d)] for d in days) <= 1)

    # Per-day activity count & duration limits
    for d in days:
        max_count = 2 if d in (1, duration_days) and duration_days > 2 else max_activities_per_day
        model.Add(sum(x[(i, d)] for i in range(num_acts)) <= max_count)
        model.Add(
            sum(x[(i, d)] * (activities[i].duration_minutes + 20) for i in range(num_acts))
            <= day_capacities[d]
        )

    # Budget constraint (integer INR)
    budget_limit_int = max(0, int(round(activity_budget_inr)))
    model.Add(
        sum(
            x[(i, d)] * int(round(float(activities[i].estimated_cost_inr)))
            for i in range(num_acts)
            for d in days
        )
        <= budget_limit_int
    )

    # Maximize preference utility + slight preference for spreading across earlier/balanced days
    objective_terms = []
    for i, act in enumerate(activities):
        base_score = score_activity(act, preferred_categories, prefer_indoor_midday)
        for d in days:
            objective_terms.append(x[(i, d)] * base_score)
    model.Maximize(sum(objective_terms))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 2.0
    status = solver.Solve(model)

    selected_by_day: Dict[int, List[Activity]] = {d: [] for d in days}
    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        for d in days:
            for i, act in enumerate(activities):
                if solver.Value(x[(i, d)]) == 1:
                    selected_by_day[d].append(act)
    else:
        warnings.append("OR-Tools solver could not find a feasible selection within activity budget.")

    # Order each day's stops via NetworkX route ordering and assign concrete HH:MM slots
    slot_rank = {"morning": 0, "afternoon": 1, "evening": 2}
    scheduled_by_day: Dict[int, List[ScheduledStop]] = {d: [] for d in days}

    for d in days:
        day_acts = selected_by_day[d]
        if not day_acts:
            continue

        # Sort primarily by preferred time slot, tie-broken by NetworkX nearest-neighbor order
        place_order = order_places_for_day(
            graph,
            [a.place_id for a in day_acts],
            anchor_place_id=anchor_place_id,
        )
        place_rank = {pid: idx for idx, pid in enumerate(place_order)}
        day_acts.sort(
            key=lambda a: (
                slot_rank.get(a.best_time_slot or "afternoon", 1),
                place_rank.get(a.place_id, 99),
            )
        )

        win_start, win_end = day_windows[d]
        cursor = win_start
        prev_place_id = anchor_place_id

        for act in day_acts:
            transit_min = get_transit_minutes(graph, prev_place_id, act.place_id)
            open_min = parse_hhmm_to_minutes(act.open_time, default=8 * 60)
            close_min = parse_hhmm_to_minutes(act.close_time, default=23 * 60)

            proposed_start = max(cursor + transit_min, open_min)
            # Nudge evening-slotted items to at least 16:30 when day allows
            if act.best_time_slot == "evening" and proposed_start < 16 * 60 + 30:
                if max(proposed_start, 16 * 60 + 30) + act.duration_minutes <= min(win_end, close_min):
                    proposed_start = 16 * 60 + 30

            proposed_end = proposed_start + act.duration_minutes
            if proposed_end > min(win_end, close_min):
                # Try fitting earlier without evening nudge
                fallback_start = max(cursor + transit_min, open_min)
                if fallback_start + act.duration_minutes <= min(win_end, close_min):
                    proposed_start = fallback_start
                    proposed_end = proposed_start + act.duration_minutes
                else:
                    warnings.append(
                        f"Skipped '{act.title}' on Day {d} due to closing/window constraint."
                    )
                    continue

            reasons = []
            if act.category.lower() in preferred_categories:
                reasons.append(f"matches '{act.category}' interest")
            if prefer_indoor_midday and act.indoor:
                reasons.append("indoor climate-friendly stop")
            if act.open_time and act.close_time:
                reasons.append(f"fits {act.open_time}-{act.close_time} hours")
            reasons.append(f"~{transit_min} min transit via NetworkX route")

            scheduled_by_day[d].append(
                ScheduledStop(
                    day_number=d,
                    activity=act,
                    place=places_by_id.get(act.place_id),
                    start_time=minutes_to_hhmm(proposed_start),
                    end_time=minutes_to_hhmm(proposed_end),
                    travel_time_minutes=transit_min,
                    rationale="Selected because it " + "; ".join(reasons) + ".",
                )
            )
            cursor = proposed_end + 20  # short rest/meal buffer
            prev_place_id = act.place_id

    return scheduled_by_day, warnings


def detect_schedule_conflicts(
    *,
    items_with_meta: Sequence[Dict],
    budget_limit_inr: Optional[float] = None,
) -> List[ScheduleConflict]:
    """Detect time overlaps, invalid durations, opening-hour violations, and budget overruns."""
    conflicts: List[ScheduleConflict] = []
    by_day: Dict[int, List[Dict]] = {}
    total_cost = 0.0

    for item in items_with_meta:
        day_num = int(item["day_number"])
        by_day.setdefault(day_num, []).append(item)
        if item.get("status") != "cancelled":
            total_cost += float(item.get("estimated_cost_inr") or 0.0)

    for day_num, day_items in sorted(by_day.items()):
        active_items = [it for it in day_items if it.get("status") != "cancelled"]
        active_items.sort(key=lambda it: (parse_hhmm_to_minutes(it["start_time"]), it.get("sort_order", 0)))

        for idx, curr in enumerate(active_items):
            start_m = parse_hhmm_to_minutes(curr["start_time"], default=-1)
            end_m = parse_hhmm_to_minutes(curr["end_time"], default=-1)
            if start_m < 0 or end_m <= start_m:
                conflicts.append(
                    ScheduleConflict(
                        conflict_type="invalid_time_range",
                        severity="high",
                        day_number=day_num,
                        item_ids=[curr["id"]],
                        message=f"Day {day_num}: '{curr['title']}' has invalid time range {curr['start_time']}–{curr['end_time']}.",
                    )
                )
                continue

            # Opening hours check if activity open/close supplied
            open_str = curr.get("open_time")
            close_str = curr.get("close_time")
            if open_str and close_str:
                open_m = parse_hhmm_to_minutes(open_str)
                close_m = parse_hhmm_to_minutes(close_str)
                if start_m < open_m or end_m > close_m:
                    conflicts.append(
                        ScheduleConflict(
                            conflict_type="outside_opening_hours",
                            severity="high",
                            day_number=day_num,
                            item_ids=[curr["id"]],
                            message=(
                                f"Day {day_num}: '{curr['title']}' ({curr['start_time']}–{curr['end_time']}) "
                                f"is outside venue opening hours ({open_str}–{close_str})."
                            ),
                        )
                    )

            if idx > 0:
                prev = active_items[idx - 1]
                prev_end_m = parse_hhmm_to_minutes(prev["end_time"])
                transit_m = int(curr.get("travel_time_minutes") or 0)
                if start_m < prev_end_m:
                    conflicts.append(
                        ScheduleConflict(
                            conflict_type="time_overlap",
                            severity="high",
                            day_number=day_num,
                            item_ids=[prev["id"], curr["id"]],
                            message=(
                                f"Day {day_num}: '{curr['title']}' ({curr['start_time']}) overlaps with "
                                f"'{prev['title']}' (ends {prev['end_time']})."
                            ),
                        )
                    )
                elif transit_m > 0 and start_m < prev_end_m + transit_m:
                    conflicts.append(
                        ScheduleConflict(
                            conflict_type="insufficient_transit_buffer",
                            severity="medium",
                            day_number=day_num,
                            item_ids=[prev["id"], curr["id"]],
                            message=(
                                f"Day {day_num}: Only {start_m - prev_end_m} min between '{prev['title']}' "
                                f"and '{curr['title']}', but estimated transit is {transit_m} min."
                            ),
                        )
                    )

    if budget_limit_inr is not None and total_cost > budget_limit_inr:
        conflicts.append(
            ScheduleConflict(
                conflict_type="budget_overrun",
                severity="medium",
                day_number=None,
                item_ids=[],
                message=(
                    f"Estimated itinerary cost (₹{total_cost:,.0f}) exceeds trip budget "
                    f"(₹{budget_limit_inr:,.0f})."
                ),
            )
        )

    return conflicts
