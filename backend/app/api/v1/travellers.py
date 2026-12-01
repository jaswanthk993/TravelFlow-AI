from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.agents.preference_agent import PersonalPreferenceAgent, PreferenceToolBox
from app.db.session import get_db
from app.models import TravellerPreference, User
from app.schemas.agent import AgentResponse
from app.schemas.traveller import (
    OnboardingSubmitRequest,
    PreferenceCreate,
    PreferenceInferenceRequest,
    PreferenceRead,
    PreferenceUpdate,
    TravellerProfileCreate,
    TravellerProfileRead,
    TravellerProfileUpdate,
)

router = APIRouter(prefix="/travellers", tags=["travellers"])


class OnboardingResponse(BaseModel):
    profile: TravellerProfileRead
    agent_response: AgentResponse


def _serialize_profile(db: Session, user: User) -> TravellerProfileRead:
    explicit_count = (
        db.query(TravellerPreference)
        .filter(
            TravellerPreference.user_id == user.id,
            TravellerPreference.source_type == "explicit",
        )
        .count()
    )
    inferred_count = (
        db.query(TravellerPreference)
        .filter(
            TravellerPreference.user_id == user.id,
            TravellerPreference.source_type == "inferred",
        )
        .count()
    )
    return TravellerProfileRead(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        home_city=user.home_city,
        preferred_currency=user.preferred_currency,
        is_active=user.is_active,
        created_at=user.created_at,
        updated_at=user.updated_at,
        explicit_preference_count=explicit_count,
        inferred_preference_count=inferred_count,
    )


def _get_user_or_404(db: Session, user_id: str) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Traveller '{user_id}' was not found.",
        )
    return user


@router.get("", response_model=List[TravellerProfileRead])
def list_travellers(db: Session = Depends(get_db)) -> List[TravellerProfileRead]:
    users = db.query(User).order_by(User.created_at.desc()).all()
    return [_serialize_profile(db, user) for user in users]


@router.post("", response_model=TravellerProfileRead, status_code=status.HTTP_201_CREATED)
def create_traveller(
    payload: TravellerProfileCreate,
    db: Session = Depends(get_db),
) -> TravellerProfileRead:
    toolbox = PreferenceToolBox(db)
    existing = toolbox.get_profile_by_email(payload.email)
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A traveller profile with email '{payload.email}' already exists.",
        )
    user = toolbox.create_or_update_profile(payload)
    db.commit()
    db.refresh(user)
    return _serialize_profile(db, user)


@router.post("/onboarding", response_model=OnboardingResponse, status_code=status.HTTP_201_CREATED)
def submit_onboarding(
    payload: OnboardingSubmitRequest,
    db: Session = Depends(get_db),
) -> OnboardingResponse:
    agent = PersonalPreferenceAgent(db)
    agent_resp = agent.complete_onboarding(payload)
    user = _get_user_or_404(db, agent_resp.result["user_id"])
    return OnboardingResponse(
        profile=_serialize_profile(db, user),
        agent_response=agent_resp,
    )


@router.post("/demo-profile", response_model=OnboardingResponse)
def load_demo_traveller(db: Session = Depends(get_db)) -> OnboardingResponse:
    """Create or refresh the synthetic Dubai demo traveller profile (₹60,000 solo trip)."""
    demo_payload = OnboardingSubmitRequest(
        email="aarav.demo@travelflow.local",
        full_name="Aarav Mehta (Synthetic Demo)",
        home_city="Bengaluru",
        preferred_currency="INR",
        interests=["technology", "sightseeing", "food", "shopping"],
        budget_limit_inr=60000.0,
        transport_mode="metro_and_taxi",
        travel_pace="balanced",
        travel_notes=(
            "Travelling solo to Dubai for 5 days. Prefer air-conditioned indoor attractions "
            "during midday heat and taking the metro where convenient."
        ),
    )
    agent = PersonalPreferenceAgent(db)
    agent_resp = agent.complete_onboarding(demo_payload)
    user = _get_user_or_404(db, agent_resp.result["user_id"])
    return OnboardingResponse(
        profile=_serialize_profile(db, user),
        agent_response=agent_resp,
    )


@router.get("/{user_id}", response_model=TravellerProfileRead)
def get_traveller(user_id: str, db: Session = Depends(get_db)) -> TravellerProfileRead:
    user = _get_user_or_404(db, user_id)
    return _serialize_profile(db, user)


@router.patch("/{user_id}", response_model=TravellerProfileRead)
def update_traveller(
    user_id: str,
    payload: TravellerProfileUpdate,
    db: Session = Depends(get_db),
) -> TravellerProfileRead:
    user = _get_user_or_404(db, user_id)
    toolbox = PreferenceToolBox(db)
    updated = toolbox.patch_profile(user, payload)
    db.commit()
    db.refresh(updated)
    return _serialize_profile(db, updated)


@router.get("/{user_id}/preferences", response_model=List[PreferenceRead])
def list_traveller_preferences(
    user_id: str,
    source_type: Optional[str] = Query(default=None, pattern="^(explicit|inferred)$"),
    category: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[PreferenceRead]:
    _get_user_or_404(db, user_id)
    toolbox = PreferenceToolBox(db)
    prefs = toolbox.list_preferences(user_id, source_type=source_type, category=category)
    return [PreferenceRead.model_validate(pref) for pref in prefs]


@router.post(
    "/{user_id}/preferences",
    response_model=PreferenceRead,
    status_code=status.HTTP_201_CREATED,
)
def create_traveller_preference(
    user_id: str,
    payload: PreferenceCreate,
    upsert: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> PreferenceRead:
    _get_user_or_404(db, user_id)
    if not upsert:
        existing = (
            db.query(TravellerPreference)
            .filter(
                TravellerPreference.user_id == user_id,
                TravellerPreference.category == payload.category,
                TravellerPreference.key == payload.key,
            )
            .first()
        )
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Preference '{payload.category}:{payload.key}' already exists.",
            )

    toolbox = PreferenceToolBox(db)
    pref = toolbox.upsert_preference(user_id, payload)
    db.commit()
    db.refresh(pref)
    return PreferenceRead.model_validate(pref)


@router.patch("/{user_id}/preferences/{pref_id}", response_model=PreferenceRead)
def update_traveller_preference(
    user_id: str,
    pref_id: str,
    payload: PreferenceUpdate,
    db: Session = Depends(get_db),
) -> PreferenceRead:
    _get_user_or_404(db, user_id)
    pref = db.get(TravellerPreference, pref_id)
    if pref is None or pref.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Preference '{pref_id}' was not found for traveller '{user_id}'.",
        )
    toolbox = PreferenceToolBox(db)
    updated = toolbox.update_preference(pref, payload)
    db.commit()
    db.refresh(updated)
    return PreferenceRead.model_validate(updated)


@router.delete("/{user_id}/preferences/{pref_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_traveller_preference(
    user_id: str,
    pref_id: str,
    db: Session = Depends(get_db),
) -> None:
    _get_user_or_404(db, user_id)
    pref = db.get(TravellerPreference, pref_id)
    if pref is None or pref.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Preference '{pref_id}' was not found for traveller '{user_id}'.",
        )
    toolbox = PreferenceToolBox(db)
    toolbox.delete_preference(pref)
    db.commit()


@router.post("/{user_id}/preferences/infer", response_model=AgentResponse)
def infer_traveller_preferences(
    user_id: str,
    payload: PreferenceInferenceRequest,
    db: Session = Depends(get_db),
) -> AgentResponse:
    _get_user_or_404(db, user_id)
    agent = PersonalPreferenceAgent(db)
    return agent.infer_from_notes(user_id, payload.notes, commit=True)
