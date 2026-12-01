from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


PreferenceCategory = Literal[
    "interest",
    "budget",
    "transport",
    "dietary",
    "pace",
    "accommodation",
]
PreferenceSourceType = Literal["explicit", "inferred"]


class TravellerProfileBase(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    full_name: str = Field(..., min_length=1, max_length=150)
    home_city: Optional[str] = Field(default=None, max_length=120)
    preferred_currency: str = Field(default="INR", min_length=3, max_length=10)

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if "@" not in cleaned or "." not in cleaned.split("@")[-1]:
            raise ValueError("Must be a valid email address.")
        return cleaned

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Full name cannot be blank.")
        return cleaned


class TravellerProfileCreate(TravellerProfileBase):
    pass


class TravellerProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=1, max_length=150)
    home_city: Optional[str] = Field(default=None, max_length=120)
    preferred_currency: Optional[str] = Field(default=None, min_length=3, max_length=10)
    is_active: Optional[bool] = None


class TravellerProfileRead(TravellerProfileBase):
    id: str
    is_active: bool
    created_at: datetime
    updated_at: datetime
    explicit_preference_count: int = 0
    inferred_preference_count: int = 0

    model_config = {"from_attributes": True}


class PreferenceCreate(BaseModel):
    category: PreferenceCategory
    key: str = Field(..., min_length=1, max_length=100)
    value_json: Dict[str, Any]
    source_type: PreferenceSourceType = "explicit"
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    evidence_text: Optional[str] = Field(default=None, max_length=500)
    is_active: bool = True

    @field_validator("key")
    @classmethod
    def normalize_key(cls, value: str) -> str:
        cleaned = value.strip().lower().replace(" ", "_")
        if not cleaned:
            raise ValueError("Preference key cannot be blank.")
        return cleaned


class PreferenceUpdate(BaseModel):
    value_json: Optional[Dict[str, Any]] = None
    source_type: Optional[PreferenceSourceType] = None
    confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    evidence_text: Optional[str] = Field(default=None, max_length=500)
    is_active: Optional[bool] = None


class PreferenceRead(BaseModel):
    id: str
    user_id: str
    category: str
    key: str
    value_json: Dict[str, Any]
    source_type: str
    confidence: float
    evidence_text: Optional[str]
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class OnboardingSubmitRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    full_name: str = Field(..., min_length=1, max_length=150)
    home_city: Optional[str] = Field(default=None, max_length=120)
    preferred_currency: str = Field(default="INR", min_length=3, max_length=10)
    interests: List[str] = Field(default_factory=list)
    budget_limit_inr: float = Field(default=60000.0, gt=0)
    transport_mode: str = Field(default="metro_and_taxi", max_length=60)
    travel_pace: str = Field(default="balanced", max_length=40)
    travel_notes: Optional[str] = Field(default=None, max_length=1000)


class PreferenceInferenceRequest(BaseModel):
    notes: str = Field(..., min_length=3, max_length=2000)
