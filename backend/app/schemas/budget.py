from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.agent import AgentResponse


ExpenseCategory = Literal[
    "flights",
    "accommodation",
    "activities",
    "food",
    "shopping",
    "transport",
    "misc",
]


class ExpenseCreate(BaseModel):
    category: ExpenseCategory
    description: str = Field(..., min_length=2, max_length=255)
    amount_inr: float = Field(..., gt=0)
    expense_type: Literal["estimated", "actual"] = "actual"
    itinerary_item_id: Optional[str] = None


class ExpenseRead(BaseModel):
    id: str
    trip_id: str
    budget_id: str
    itinerary_item_id: Optional[str]
    category: str
    description: str
    amount_inr: float
    expense_type: str
    incurred_at: Optional[datetime]
    is_synthetic: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class CategoryBreakdown(BaseModel):
    category: str
    allocated_inr: float
    estimated_inr: float
    actual_inr: float
    remaining_vs_allocated_inr: float


class CostSavingSuggestion(BaseModel):
    title: str
    category: str
    potential_savings_inr: float
    rationale: str
    target_item_id: Optional[str] = None
    replacement_activity_id: Optional[str] = None


class BudgetOverviewRead(BaseModel):
    trip_id: str
    trip_title: str
    currency: str
    total_budget_inr: float
    estimated_total_inr: float
    actual_spent_inr: float
    remaining_estimated_inr: float
    remaining_actual_inr: float
    utilization_pct: float
    alert_threshold_pct: int
    is_over_budget: bool
    is_near_limit: bool
    category_breakdown: List[CategoryBreakdown]
    expenses: List[ExpenseRead]
    suggestions: List[CostSavingSuggestion] = Field(default_factory=list)


class BudgetAnalysisResponse(BaseModel):
    overview: BudgetOverviewRead
    agent_response: AgentResponse


class MapMarkerRead(BaseModel):
    item_id: str
    place_id: str
    place_name: str
    title: str
    category: str
    day_number: int
    start_time: str
    end_time: str
    latitude: float
    longitude: float
    estimated_cost_inr: float
    travel_time_minutes: int
    status: str
    is_synthetic: bool


class MapDayRouteRead(BaseModel):
    day_number: int
    date: str
    theme: Optional[str]
    total_distance_km: float
    total_transit_minutes: int
    coordinates: List[List[float]]
    markers: List[MapMarkerRead]


class TripMapRead(BaseModel):
    trip_id: str
    trip_title: str
    destination_name: str
    center_lat: float
    center_lon: float
    total_distance_km: float
    total_transit_minutes: int
    day_routes: List[MapDayRouteRead]
    markers: List[MapMarkerRead]
