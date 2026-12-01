from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.agent import AgentResponse


class GenerateRecoveryRequest(BaseModel):
    disruption_case_id: str


class RecoveryOptionRead(BaseModel):
    id: str
    disruption_case_id: str
    trip_id: str
    proposed_version_id: Optional[str]
    proposed_version_number: Optional[int] = None
    approval_id: Optional[str] = None
    title: str
    strategy: str
    description: str
    estimated_cost_delta_inr: float
    estimated_time_delta_minutes: int
    comparison_diff_json: Dict[str, Any]
    confidence: float
    is_recommended: bool
    is_synthetic: bool
    status: str
    created_at: datetime


class ReplanGenerationResponse(BaseModel):
    disruption_case_id: str
    options: List[RecoveryOptionRead]
    agent_response: AgentResponse


class ApprovalDecisionRequest(BaseModel):
    decision: Literal["approved", "rejected"]
    decision_note: Optional[str] = Field(default=None, max_length=500)


class ApprovalRead(BaseModel):
    id: str
    trip_id: str
    disruption_case_id: Optional[str]
    recovery_option_id: Optional[str]
    proposed_version_id: Optional[str]
    action_type: str
    title: str
    description: str
    requested_by_agent: str
    status: str
    decision_note: Optional[str]
    decided_at: Optional[datetime]
    payload_json: Dict[str, Any]
    created_at: datetime
    comparison_diff: Optional[Dict[str, Any]] = None

    model_config = {"from_attributes": True}
