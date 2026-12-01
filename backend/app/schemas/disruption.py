from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.agent import AgentResponse


class SimulateFlightDisruptionRequest(BaseModel):
    flight_ref: str = Field(default="SYN-EK501", min_length=2, max_length=60)
    status: Literal["cancelled", "delayed"] = "cancelled"
    delay_minutes: int = Field(default=360, ge=30, le=1440)
    reason: str = Field(
        default="Simulated weather and operational crew rotation cancellation (Synthetic Demo).",
        min_length=4,
        max_length=500,
    )


class ManualDisruptionRequest(BaseModel):
    event_type: Literal["flight_status", "weather", "venue_closure", "manual_alert"] = "manual_alert"
    title: str = Field(..., min_length=3, max_length=200)
    description: str = Field(..., min_length=4, max_length=1000)
    status: Literal["delayed", "cancelled", "advisory"] = "cancelled"
    provider_ref: Optional[str] = Field(default=None, max_length=100)
    day_number: Optional[int] = Field(default=None, ge=1, le=14)
    severity: Literal["low", "medium", "high", "critical"] = "high"


class TravelEventRead(BaseModel):
    id: str
    trip_id: str
    event_type: str
    provider_ref: Optional[str]
    title: str
    description: Optional[str]
    status: str
    source_kind: str
    evidence_summary: Optional[str]
    is_synthetic: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class AffectedItemSummary(BaseModel):
    item_id: str
    day_number: int
    title: str
    item_type: str
    start_time: str
    end_time: str
    estimated_cost_inr: float


class DisruptionCaseRead(BaseModel):
    id: str
    trip_id: str
    travel_event_id: str
    severity: str
    status: str
    summary: str
    affected_item_ids_json: List[str]
    impact_analysis_json: Dict[str, Any]
    created_at: datetime
    travel_event: TravelEventRead
    affected_items: List[AffectedItemSummary] = Field(default_factory=list)


class DisruptionReportResponse(BaseModel):
    disruption_case: DisruptionCaseRead
    agent_response: AgentResponse


class NotificationRead(BaseModel):
    id: str
    user_id: str
    trip_id: Optional[str]
    category: str
    severity: str
    title: str
    message: str
    is_read: bool
    action_url: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}
