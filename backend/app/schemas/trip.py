from datetime import date, datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.agent import AgentResponse


class DestinationRead(BaseModel):
    id: str
    name: str
    country: str
    city: str
    timezone: str
    currency: str
    latitude: float
    longitude: float
    description: Optional[str]
    is_synthetic: bool
    place_count: int = 0
    activity_count: int = 0

    model_config = {"from_attributes": True}


class TripCreateRequest(BaseModel):
    user_id: str
    destination_id: str = "dest-dubai-synthetic"
    title: str = Field(..., min_length=2, max_length=200)
    start_date: date
    duration_days: int = Field(default=5, ge=1, le=14)
    traveller_count: int = Field(default=1, ge=1, le=12)
    budget_limit_inr: float = Field(default=60000.0, gt=0)
    notes: Optional[str] = Field(default=None, max_length=1000)
    generate_itinerary: bool = True

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Trip title cannot be blank.")
        return cleaned


class DemoDubaiTripRequest(BaseModel):
    user_id: Optional[str] = None
    start_date: Optional[date] = None


class ItineraryItemCreate(BaseModel):
    day_number: int = Field(..., ge=1, le=14)
    title: str = Field(..., min_length=2, max_length=200)
    item_type: Literal["flight", "hotel", "activity", "meal", "transit", "buffer"] = "activity"
    start_time: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    end_time: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    place_id: Optional[str] = None
    activity_id: Optional[str] = None
    travel_time_minutes: int = Field(default=15, ge=0)
    estimated_cost_inr: float = Field(default=0.0, ge=0)
    rationale: Optional[str] = Field(default=None, max_length=500)


class ItineraryItemUpdate(BaseModel):
    start_time: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    end_time: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    status: Optional[Literal["scheduled", "affected", "rescheduled", "cancelled", "completed"]] = None
    rationale: Optional[str] = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def validate_times_if_both_set(self) -> "ItineraryItemUpdate":
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValueError("end_time must be after start_time.")
        return self


class ItineraryItemRead(BaseModel):
    id: str
    itinerary_day_id: str
    activity_id: Optional[str]
    place_id: Optional[str]
    place_name: Optional[str] = None
    category: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    open_time: Optional[str] = None
    close_time: Optional[str] = None
    title: str
    item_type: str
    start_time: str
    end_time: str
    sort_order: int
    travel_time_minutes: int
    estimated_cost_inr: float
    status: str
    booking_status: str
    rationale: Optional[str]
    is_synthetic: bool


class ItineraryDayRead(BaseModel):
    id: str
    day_number: int
    date: date
    theme: Optional[str]
    notes: Optional[str]
    items: List[ItineraryItemRead] = Field(default_factory=list)


class ItineraryVersionSummary(BaseModel):
    id: str
    version_number: int
    parent_version_id: Optional[str]
    status: str
    change_summary: Optional[str]
    created_by_agent: Optional[str]
    total_estimated_cost_inr: float
    is_locked: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class ScheduleConflictRead(BaseModel):
    conflict_type: str
    severity: str
    day_number: Optional[int]
    item_ids: List[str] = Field(default_factory=list)
    message: str


class TripSummaryRead(BaseModel):
    id: str
    user_id: str
    destination_id: str
    destination_name: str
    title: str
    status: str
    start_date: date
    end_date: date
    duration_days: int
    traveller_count: int
    budget_limit_inr: float
    active_version_id: Optional[str]
    version_count: int
    total_estimated_cost_inr: float
    is_synthetic: bool
    created_at: datetime


class TripDetailRead(BaseModel):
    trip: TripSummaryRead
    active_version: Optional[ItineraryVersionSummary]
    versions: List[ItineraryVersionSummary] = Field(default_factory=list)
    days: List[ItineraryDayRead] = Field(default_factory=list)
    conflicts: List[ScheduleConflictRead] = Field(default_factory=list)
    route_metrics: Dict[str, Any] = Field(default_factory=dict)


class TripGenerationResponse(BaseModel):
    detail: TripDetailRead
    agent_response: AgentResponse
