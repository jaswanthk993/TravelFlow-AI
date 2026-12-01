from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class EvidenceItem(BaseModel):
    source: str
    detail: str
    is_synthetic: bool = False


class AgentResponse(BaseModel):
    """Standard structured response schema enforced across all TravelFlow AI agents."""

    agent_name: str
    status: Literal["success", "partial", "needs_input", "awaiting_approval", "error"]
    result: Dict[str, Any] = Field(default_factory=dict)
    evidence: List[EvidenceItem] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    requires_approval: bool = False
    next_action: Optional[str] = None
