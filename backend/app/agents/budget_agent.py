"""Budget Management Agent and registered budget/expense tools."""

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Activity, AuditLog, Budget, Expense, ItineraryItem, Trip
from app.providers.base import BaseModelProvider, ModelCompletionRequest, get_model_provider
from app.schemas.agent import AgentResponse, EvidenceItem
from app.schemas.budget import (
    BudgetOverviewRead,
    CategoryBreakdown,
    CostSavingSuggestion,
    ExpenseCreate,
    ExpenseRead,
)

ALL_CATEGORIES = [
    "flights",
    "accommodation",
    "activities",
    "food",
    "shopping",
    "transport",
    "misc",
]


class BudgetToolBox:
    """Registered tools for managing trip budgets and expense ledgers."""

    def __init__(self, db: Session):
        self.db = db

    def _audit(
        self,
        *,
        user_id: Optional[str],
        trip_id: str,
        actor_type: str,
        actor_name: str,
        action: str,
        entity_type: str,
        entity_id: Optional[str],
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
                source_label="budget_ledger",
                evidence_json=evidence,
                before_state_json=before_state,
                after_state_json=after_state,
            )
        )

    def ensure_budget(self, trip: Trip) -> Budget:
        budget = self.db.query(Budget).filter(Budget.trip_id == trip.id).first()
        if budget is not None:
            return budget
        total = float(trip.budget_limit_inr)
        budget = Budget(
            trip_id=trip.id,
            currency="INR",
            total_budget_inr=trip.budget_limit_inr,
            estimated_total_inr=Decimal("0.00"),
            actual_spent_inr=Decimal("0.00"),
            category_allocations_json={
                "flights": round(total * 0.40, 2),
                "accommodation": round(total * 0.25, 2),
                "activities": round(total * 0.20, 2),
                "food": round(total * 0.10, 2),
                "shopping": round(total * 0.05, 2),
            },
            alert_threshold_pct=85,
        )
        self.db.add(budget)
        self.db.flush()
        return budget

    def recalculate_totals(self, budget: Budget) -> Budget:
        expenses = self.db.query(Expense).filter(Expense.budget_id == budget.id).all()
        est_sum = sum(
            (e.amount_inr for e in expenses if e.expense_type == "estimated"),
            Decimal("0.00"),
        )
        act_sum = sum(
            (e.amount_inr for e in expenses if e.expense_type == "actual"),
            Decimal("0.00"),
        )
        budget.estimated_total_inr = est_sum
        budget.actual_spent_inr = act_sum
        self.db.flush()
        return budget

    def add_expense(self, trip: Trip, payload: ExpenseCreate) -> Expense:
        budget = self.ensure_budget(trip)
        expense = Expense(
            trip_id=trip.id,
            budget_id=budget.id,
            itinerary_item_id=payload.itinerary_item_id,
            category=payload.category,
            description=payload.description.strip(),
            amount_inr=Decimal(str(round(payload.amount_inr, 2))),
            expense_type=payload.expense_type,
            incurred_at=datetime.now(timezone.utc) if payload.expense_type == "actual" else None,
            is_synthetic=False if payload.expense_type == "actual" else True,
        )
        self.db.add(expense)
        self.db.flush()
        self.recalculate_totals(budget)

        self._audit(
            user_id=trip.user_id,
            trip_id=trip.id,
            actor_type="user",
            actor_name="traveller",
            action="add_expense",
            entity_type="expenses",
            entity_id=expense.id,
            evidence={"category": expense.category, "type": expense.expense_type},
            after_state={
                "amount_inr": float(expense.amount_inr),
                "actual_spent_inr": float(budget.actual_spent_inr),
            },
        )
        return expense

    def delete_expense(self, trip: Trip, expense: Expense) -> None:
        budget = self.ensure_budget(trip)
        before = {
            "id": expense.id,
            "category": expense.category,
            "amount_inr": float(expense.amount_inr),
            "expense_type": expense.expense_type,
        }
        self.db.delete(expense)
        self.db.flush()
        self.recalculate_totals(budget)
        self._audit(
            user_id=trip.user_id,
            trip_id=trip.id,
            actor_type="user",
            actor_name="traveller",
            action="delete_expense",
            entity_type="expenses",
            entity_id=before["id"],
            evidence={"category": before["category"]},
            before_state=before,
            after_state={"actual_spent_inr": float(budget.actual_spent_inr)},
        )


class BudgetManagementAgent:
    """Agent 3: Estimates expenses, tracks actuals, detects overruns, and recommends savings."""

    name = "budget_management_agent"

    def __init__(self, db: Session, model_provider: Optional[BaseModelProvider] = None):
        self.db = db
        self.tools = BudgetToolBox(db)
        settings = get_settings()
        self.provider = model_provider or get_model_provider(settings.model_provider)

    def build_overview(self, trip: Trip, include_suggestions: bool = True) -> BudgetOverviewRead:
        budget = self.tools.ensure_budget(trip)
        self.tools.recalculate_totals(budget)
        expenses = (
            self.db.query(Expense)
            .filter(Expense.trip_id == trip.id)
            .order_by(Expense.expense_type.asc(), Expense.created_at.desc())
            .all()
        )

        total_budget = float(budget.total_budget_inr)
        est_total = float(budget.estimated_total_inr)
        act_total = float(budget.actual_spent_inr)
        allocations = budget.category_allocations_json or {}

        breakdown: List[CategoryBreakdown] = []
        for cat in ALL_CATEGORIES:
            alloc = float(allocations.get(cat, 0.0))
            cat_est = sum(
                float(e.amount_inr) for e in expenses if e.category == cat and e.expense_type == "estimated"
            )
            cat_act = sum(
                float(e.amount_inr) for e in expenses if e.category == cat and e.expense_type == "actual"
            )
            if alloc == 0 and cat_est == 0 and cat_act == 0:
                continue
            baseline_used = max(cat_est, cat_act)
            breakdown.append(
                CategoryBreakdown(
                    category=cat,
                    allocated_inr=round(alloc, 2),
                    estimated_inr=round(cat_est, 2),
                    actual_inr=round(cat_act, 2),
                    remaining_vs_allocated_inr=round(alloc - baseline_used, 2),
                )
            )

        effective_spend = max(est_total, act_total)
        utilization_pct = round((effective_spend / total_budget) * 100.0, 1) if total_budget > 0 else 0.0
        is_over_budget = est_total > total_budget or act_total > total_budget
        is_near_limit = utilization_pct >= float(budget.alert_threshold_pct)

        suggestions = self._generate_suggestions(trip, breakdown, is_over_budget, is_near_limit) if include_suggestions else []

        return BudgetOverviewRead(
            trip_id=trip.id,
            trip_title=trip.title,
            currency=budget.currency,
            total_budget_inr=round(total_budget, 2),
            estimated_total_inr=round(est_total, 2),
            actual_spent_inr=round(act_total, 2),
            remaining_estimated_inr=round(total_budget - est_total, 2),
            remaining_actual_inr=round(total_budget - act_total, 2),
            utilization_pct=utilization_pct,
            alert_threshold_pct=budget.alert_threshold_pct,
            is_over_budget=is_over_budget,
            is_near_limit=is_near_limit,
            category_breakdown=breakdown,
            expenses=[ExpenseRead.model_validate(e) for e in expenses],
            suggestions=suggestions,
        )

    def _generate_suggestions(
        self,
        trip: Trip,
        breakdown: List[CategoryBreakdown],
        is_over_budget: bool,
        is_near_limit: bool,
    ) -> List[CostSavingSuggestion]:
        suggestions: List[CostSavingSuggestion] = []
        if not trip.active_version_id:
            return suggestions

        scheduled_items = (
            self.db.query(ItineraryItem)
            .filter(
                ItineraryItem.version_id == trip.active_version_id,
                ItineraryItem.status != "cancelled",
            )
            .order_by(ItineraryItem.estimated_cost_inr.desc())
            .all()
        )
        scheduled_act_ids = {it.activity_id for it in scheduled_items if it.activity_id}

        # Find cheaper unscheduled activities in same destination
        cheaper_alts = (
            self.db.query(Activity)
            .filter(Activity.destination_id == trip.destination_id)
            .order_by(Activity.estimated_cost_inr.asc())
            .all()
        )
        unscheduled_alts = [a for a in cheaper_alts if a.id not in scheduled_act_ids]

        for item in scheduled_items:
            if item.item_type not in ("activity", "meal"):
                continue
            item_cost = float(item.estimated_cost_inr)
            if item_cost < 2000:
                continue
            # Look for an unscheduled lower-cost alternative
            alt = next(
                (a for a in unscheduled_alts if float(a.estimated_cost_inr) <= item_cost - 800),
                None,
            )
            if alt:
                savings = round(item_cost - float(alt.estimated_cost_inr), 2)
                suggestions.append(
                    CostSavingSuggestion(
                        title=f"Swap '{item.title}' for '{alt.title}'",
                        category="activities" if alt.category != "food" else "food",
                        potential_savings_inr=savings,
                        rationale=(
                            f"Reduces activity spend from ₹{item_cost:,.0f} to ₹{float(alt.estimated_cost_inr):,.0f} "
                            f"(synthetic catalog estimate)."
                        ),
                        target_item_id=item.id,
                        replacement_activity_id=alt.id,
                    )
                )
                unscheduled_alts.remove(alt)
                if len(suggestions) >= 2:
                    break

        for cat_row in breakdown:
            if cat_row.remaining_vs_allocated_inr < 0 and cat_row.category in ("shopping", "food", "activities"):
                suggestions.append(
                    CostSavingSuggestion(
                        title=f"Trim {cat_row.category} spend by ₹{abs(cat_row.remaining_vs_allocated_inr):,.0f}",
                        category=cat_row.category,
                        potential_savings_inr=round(abs(cat_row.remaining_vs_allocated_inr), 2),
                        rationale=(
                            f"Current {cat_row.category} outlay exceeds category allocation "
                            f"(₹{cat_row.allocated_inr:,.0f})."
                        ),
                    )
                )

        if (is_over_budget or is_near_limit) and not suggestions:
            suggestions.append(
                CostSavingSuggestion(
                    title="Use Dubai Metro Nol Pass instead of point-to-point cabs",
                    category="transport",
                    potential_savings_inr=1200.0,
                    rationale="Metro day passes reduce city transfer overhead across Downtown and Creek stops.",
                )
            )
        return suggestions

    def analyze(self, trip: Trip) -> tuple[BudgetOverviewRead, AgentResponse]:
        overview = self.build_overview(trip, include_suggestions=True)
        self.provider.generate(
            ModelCompletionRequest(
                task_name="analyze_trip_budget",
                structured_context={
                    "trip_id": trip.id,
                    "total_budget_inr": overview.total_budget_inr,
                    "estimated_total_inr": overview.estimated_total_inr,
                    "actual_spent_inr": overview.actual_spent_inr,
                },
            )
        )

        warnings: List[str] = []
        if overview.is_over_budget:
            warnings.append(
                f"Budget overrun detected: spend/estimate exceeds ₹{overview.total_budget_inr:,.0f} limit."
            )
        elif overview.is_near_limit:
            warnings.append(
                f"Budget utilization is {overview.utilization_pct}% (above {overview.alert_threshold_pct}% alert threshold)."
            )

        self.tools._audit(
            user_id=trip.user_id,
            trip_id=trip.id,
            actor_type="agent",
            actor_name=self.name,
            action="analyze_budget",
            entity_type="budgets",
            entity_id=trip.id,
            evidence={
                "utilization_pct": overview.utilization_pct,
                "is_over_budget": overview.is_over_budget,
                "suggestion_count": len(overview.suggestions),
            },
        )
        self.db.commit()

        resp = AgentResponse(
            agent_name=self.name,
            status="partial" if overview.is_over_budget else "success",
            result={
                "trip_id": trip.id,
                "total_budget_inr": overview.total_budget_inr,
                "estimated_total_inr": overview.estimated_total_inr,
                "actual_spent_inr": overview.actual_spent_inr,
                "remaining_actual_inr": overview.remaining_actual_inr,
                "utilization_pct": overview.utilization_pct,
                "is_over_budget": overview.is_over_budget,
                "suggestion_count": len(overview.suggestions),
            },
            evidence=[
                EvidenceItem(
                    source="budget_ledger_analysis",
                    detail=(
                        f"Evaluated {len(overview.expenses)} expense entries across "
                        f"{len(overview.category_breakdown)} categories."
                    ),
                    is_synthetic=True,
                )
            ],
            warnings=warnings,
            confidence=0.95,
            requires_approval=False,
            next_action="apply_cost_saving_or_monitor" if overview.is_over_budget else "budget_on_track",
        )
        return overview, resp
