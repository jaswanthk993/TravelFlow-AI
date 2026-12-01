from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.schemas.agent import AgentResponse


class AgentSpecRead(BaseModel):
    name: str
    display_name: str
    role: str
    capabilities: List[str]
    allowed_tools: List[str]
    status: str


class ToolSpecRead(BaseModel):
    name: str
    owner_agent: str
    description: str
    mutates_state: bool
    requires_approval: bool


class RegistryOverviewRead(BaseModel):
    agents: List[AgentSpecRead]
    tools: List[ToolSpecRead]


class OrchestratorRunCreate(BaseModel):
    trigger_type: str = Field(default="custom_request", max_length=60)
    user_request: str = Field(..., min_length=2, max_length=2000)
    trip_id: Optional[str] = None
    user_id: Optional[str] = None


class AgentTaskRead(BaseModel):
    id: str
    agent_name: str
    task_name: str
    sequence_order: int
    status: str
    input_json: Dict[str, Any]
    output_json: Dict[str, Any]
    evidence_json: List[Dict[str, Any]]
    warnings_json: List[str]
    confidence: Optional[float]
    requires_approval: bool
    error_message: Optional[str]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]

    model_config = {"from_attributes": True}


class AgentRunRead(BaseModel):
    id: str
    trip_id: Optional[str]
    user_id: Optional[str]
    trigger_type: str
    user_request: str
    orchestrator_plan_json: Dict[str, Any]
    status: str
    final_summary: Optional[str]
    started_at: datetime
    completed_at: Optional[datetime]
    tasks: List[AgentTaskRead] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class AuditLogRead(BaseModel):
    id: str
    user_id: Optional[str]
    trip_id: Optional[str]
    agent_run_id: Optional[str]
    actor_type: str
    actor_name: str
    action: str
    entity_type: str
    entity_id: Optional[str]
    source_label: str
    evidence_json: Dict[str, Any]
    created_at: datetime

    model_config = {"from_attributes": True}


class AssistantBriefingRead(BaseModel):
    trip_id: str
    trip_title: str
    destination: str
    summary: str
    daily_schedules: List[Dict[str, Any]]
    packing_list: List[Dict[str, Any]]
    checklist: List[Dict[str, Any]]
    reminders: List[Dict[str, Any]]
    is_synthetic: bool
    agent_response: AgentResponse
