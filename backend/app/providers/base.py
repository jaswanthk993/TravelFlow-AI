from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ModelMessage(BaseModel):
    role: str
    content: str


class ModelCompletionRequest(BaseModel):
    task_name: str
    messages: List[ModelMessage] = Field(default_factory=list)
    structured_context: Dict[str, Any] = Field(default_factory=dict)
    max_tokens: Optional[int] = None


class ModelCompletionResponse(BaseModel):
    provider_name: str
    model_name: str
    is_deterministic: bool = True
    content: str
    structured_output: Dict[str, Any] = Field(default_factory=dict)
    warnings: List[str] = Field(default_factory=list)


class BaseModelProvider(ABC):
    """Pluggable provider interface allowing future LLM integration without altering agents."""

    provider_name: str = "base"
    model_name: str = "unspecified"

    @abstractmethod
    def generate(self, request: ModelCompletionRequest) -> ModelCompletionResponse:
        """Produce structured reasoning or text output for an agent step."""


class DeterministicLocalProvider(BaseModelProvider):
    """Zero-cost local provider used by default without paid external APIs."""

    provider_name = "deterministic_local"
    model_name = "travelflow-rule-engine-v1"

    def generate(self, request: ModelCompletionRequest) -> ModelCompletionResponse:
        return ModelCompletionResponse(
            provider_name=self.provider_name,
            model_name=self.model_name,
            is_deterministic=True,
            content=f"Deterministic reasoning completed for task '{request.task_name}'.",
            structured_output=request.structured_context,
            warnings=[],
        )


def get_model_provider(provider_name: str = "deterministic_local") -> BaseModelProvider:
    if provider_name == "deterministic_local":
        return DeterministicLocalProvider()
    raise ValueError(f"Unsupported model provider: {provider_name}")
