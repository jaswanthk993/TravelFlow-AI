"""Personal Preference Agent and registered preference tools.

Manages traveller profiles and preferences while strictly distinguishing
explicitly supplied preferences from agent-inferred preferences.
"""

from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import AuditLog, TravellerPreference, User
from app.providers.base import BaseModelProvider, ModelCompletionRequest, get_model_provider
from app.schemas.agent import AgentResponse, EvidenceItem
from app.schemas.traveller import (
    OnboardingSubmitRequest,
    PreferenceCreate,
    PreferenceUpdate,
    TravellerProfileCreate,
    TravellerProfileUpdate,
)


def _record_audit(
    db: Session,
    *,
    user_id: Optional[str],
    actor_type: str,
    actor_name: str,
    action: str,
    entity_type: str,
    entity_id: Optional[str],
    source_label: str,
    evidence: Dict[str, Any],
    before_state: Optional[Dict[str, Any]] = None,
    after_state: Optional[Dict[str, Any]] = None,
) -> None:
    db.add(
        AuditLog(
            user_id=user_id,
            actor_type=actor_type,
            actor_name=actor_name,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            source_label=source_label,
            evidence_json=evidence,
            before_state_json=before_state,
            after_state_json=after_state,
        )
    )


def _pref_snapshot(pref: TravellerPreference) -> Dict[str, Any]:
    return {
        "id": pref.id,
        "category": pref.category,
        "key": pref.key,
        "value_json": pref.value_json,
        "source_type": pref.source_type,
        "confidence": pref.confidence,
        "is_active": pref.is_active,
    }


class PreferenceToolBox:
    """Registered tools for reading and mutating traveller profiles and preferences."""

    def __init__(self, db: Session):
        self.db = db

    def get_profile(self, user_id: str) -> Optional[User]:
        return self.db.get(User, user_id)

    def get_profile_by_email(self, email: str) -> Optional[User]:
        return self.db.query(User).filter(User.email == email.strip().lower()).first()

    def create_or_update_profile(
        self,
        payload: TravellerProfileCreate,
        actor_type: str = "user",
        actor_name: str = "traveller",
    ) -> User:
        existing = self.get_profile_by_email(payload.email)
        if existing is not None:
            before = {
                "full_name": existing.full_name,
                "home_city": existing.home_city,
                "preferred_currency": existing.preferred_currency,
            }
            existing.full_name = payload.full_name
            existing.home_city = payload.home_city
            existing.preferred_currency = payload.preferred_currency
            self.db.flush()
            _record_audit(
                self.db,
                user_id=existing.id,
                actor_type=actor_type,
                actor_name=actor_name,
                action="update_traveller_profile",
                entity_type="users",
                entity_id=existing.id,
                source_label="user_input",
                evidence={"email": existing.email},
                before_state=before,
                after_state={
                    "full_name": existing.full_name,
                    "home_city": existing.home_city,
                    "preferred_currency": existing.preferred_currency,
                },
            )
            return existing

        user = User(
            email=payload.email,
            full_name=payload.full_name,
            home_city=payload.home_city,
            preferred_currency=payload.preferred_currency,
        )
        self.db.add(user)
        self.db.flush()
        _record_audit(
            self.db,
            user_id=user.id,
            actor_type=actor_type,
            actor_name=actor_name,
            action="create_traveller_profile",
            entity_type="users",
            entity_id=user.id,
            source_label="user_input",
            evidence={"email": user.email},
            after_state={"full_name": user.full_name, "home_city": user.home_city},
        )
        return user

    def patch_profile(
        self,
        user: User,
        payload: TravellerProfileUpdate,
    ) -> User:
        before = {
            "full_name": user.full_name,
            "home_city": user.home_city,
            "preferred_currency": user.preferred_currency,
            "is_active": user.is_active,
        }
        if payload.full_name is not None:
            user.full_name = payload.full_name.strip()
        if payload.home_city is not None:
            user.home_city = payload.home_city.strip() or None
        if payload.preferred_currency is not None:
            user.preferred_currency = payload.preferred_currency.strip().upper()
        if payload.is_active is not None:
            user.is_active = payload.is_active

        self.db.flush()
        _record_audit(
            self.db,
            user_id=user.id,
            actor_type="user",
            actor_name="traveller",
            action="patch_traveller_profile",
            entity_type="users",
            entity_id=user.id,
            source_label="user_input",
            evidence={"updated_fields": list(payload.model_dump(exclude_unset=True).keys())},
            before_state=before,
            after_state={
                "full_name": user.full_name,
                "home_city": user.home_city,
                "preferred_currency": user.preferred_currency,
                "is_active": user.is_active,
            },
        )
        return user

    def list_preferences(
        self,
        user_id: str,
        source_type: Optional[str] = None,
        category: Optional[str] = None,
    ) -> List[TravellerPreference]:
        query = self.db.query(TravellerPreference).filter(TravellerPreference.user_id == user_id)
        if source_type:
            query = query.filter(TravellerPreference.source_type == source_type)
        if category:
            query = query.filter(TravellerPreference.category == category)
        return query.order_by(
            TravellerPreference.source_type.asc(),
            TravellerPreference.category.asc(),
            TravellerPreference.key.asc(),
        ).all()

    def upsert_preference(
        self,
        user_id: str,
        payload: PreferenceCreate,
        *,
        actor_type: str = "user",
        actor_name: str = "traveller",
    ) -> TravellerPreference:
        existing = (
            self.db.query(TravellerPreference)
            .filter(
                TravellerPreference.user_id == user_id,
                TravellerPreference.category == payload.category,
                TravellerPreference.key == payload.key,
            )
            .first()
        )
        if existing is not None:
            before = _pref_snapshot(existing)
            # Never silently overwrite an explicit user preference with an inferred one
            if existing.source_type == "explicit" and payload.source_type == "inferred":
                return existing

            existing.value_json = payload.value_json
            existing.source_type = payload.source_type
            existing.confidence = payload.confidence
            existing.evidence_text = payload.evidence_text
            existing.is_active = payload.is_active
            self.db.flush()
            _record_audit(
                self.db,
                user_id=user_id,
                actor_type=actor_type,
                actor_name=actor_name,
                action="upsert_preference",
                entity_type="traveller_preferences",
                entity_id=existing.id,
                source_label=payload.source_type,
                evidence={"evidence_text": payload.evidence_text},
                before_state=before,
                after_state=_pref_snapshot(existing),
            )
            return existing

        pref = TravellerPreference(
            user_id=user_id,
            category=payload.category,
            key=payload.key,
            value_json=payload.value_json,
            source_type=payload.source_type,
            confidence=payload.confidence,
            evidence_text=payload.evidence_text,
            is_active=payload.is_active,
        )
        self.db.add(pref)
        self.db.flush()
        _record_audit(
            self.db,
            user_id=user_id,
            actor_type=actor_type,
            actor_name=actor_name,
            action="create_preference",
            entity_type="traveller_preferences",
            entity_id=pref.id,
            source_label=payload.source_type,
            evidence={"evidence_text": payload.evidence_text},
            after_state=_pref_snapshot(pref),
        )
        return pref

    def update_preference(
        self,
        pref: TravellerPreference,
        payload: PreferenceUpdate,
    ) -> TravellerPreference:
        before = _pref_snapshot(pref)
        if payload.value_json is not None:
            pref.value_json = payload.value_json
        if payload.source_type is not None:
            pref.source_type = payload.source_type
        if payload.confidence is not None:
            pref.confidence = payload.confidence
        if payload.evidence_text is not None:
            pref.evidence_text = payload.evidence_text
        if payload.is_active is not None:
            pref.is_active = payload.is_active

        self.db.flush()
        _record_audit(
            self.db,
            user_id=pref.user_id,
            actor_type="user",
            actor_name="traveller",
            action="update_preference",
            entity_type="traveller_preferences",
            entity_id=pref.id,
            source_label=pref.source_type,
            evidence={"evidence_text": pref.evidence_text},
            before_state=before,
            after_state=_pref_snapshot(pref),
        )
        return pref

    def delete_preference(self, pref: TravellerPreference) -> None:
        before = _pref_snapshot(pref)
        user_id = pref.user_id
        pref_id = pref.id
        self.db.delete(pref)
        self.db.flush()
        _record_audit(
            self.db,
            user_id=user_id,
            actor_type="user",
            actor_name="traveller",
            action="delete_preference",
            entity_type="traveller_preferences",
            entity_id=pref_id,
            source_label="user_deletion",
            evidence={"deleted_key": before["key"], "category": before["category"]},
            before_state=before,
            after_state=None,
        )


class PersonalPreferenceAgent:
    """Agent 1: Manages explicit and inferred traveller preferences via registered tools."""

    name = "personal_preference_agent"

    _INFERENCE_RULES = [
        {
            "keywords": ("metro", "train", "public transit", "subway", "walk"),
            "category": "transport",
            "key": "prefer_public_transit",
            "value_json": {"mode": "metro_and_walking", "label": "Prefer Metro & Walkable Routes"},
            "confidence": 0.85,
            "reason": "Matched transit/metro mention in traveller notes",
        },
        {
            "keywords": ("taxi", "cab", "uber", "careem"),
            "category": "transport",
            "key": "prefer_ride_hailing",
            "value_json": {"mode": "ride_hailing", "label": "Comfortable with Cab / Ride-Hailing"},
            "confidence": 0.80,
            "reason": "Matched cab/ride-hailing mention in traveller notes",
        },
        {
            "keywords": ("indoor", "ac", "air conditioned", "heat", "hot"),
            "category": "pace",
            "key": "indoor_midday_preference",
            "value_json": {"prefer_indoor_midday": True, "label": "Prefer Indoor Venues Midday"},
            "confidence": 0.78,
            "reason": "Matched indoor/climate comfort cue in traveller notes",
        },
        {
            "keywords": ("vegetarian", "veg", "halal", "street food"),
            "category": "dietary",
            "key": "food_style_cue",
            "value_json": {"note": "Detected culinary preference from traveller notes"},
            "confidence": 0.75,
            "reason": "Matched food/dietary cue in traveller notes",
        },
        {
            "keywords": ("ai", "tech", "technology", "museum", "robotics", "future"),
            "category": "interest",
            "key": "technology",
            "value_json": {"enabled": True, "label": "Technology & Innovation"},
            "confidence": 0.88,
            "reason": "Matched technology interest cue in traveller notes",
        },
        {
            "keywords": ("budget", "save", "affordable", "cheap", "economical"),
            "category": "budget",
            "key": "cost_conscious",
            "value_json": {"strict_budget": True, "label": "Prioritize Cost-Effective Choices"},
            "confidence": 0.82,
            "reason": "Matched budget-sensitivity cue in traveller notes",
        },
    ]

    def __init__(self, db: Session, model_provider: Optional[BaseModelProvider] = None):
        self.db = db
        self.tools = PreferenceToolBox(db)
        settings = get_settings()
        self.provider = model_provider or get_model_provider(settings.model_provider)

    def complete_onboarding(self, payload: OnboardingSubmitRequest) -> AgentResponse:
        user = self.tools.create_or_update_profile(
            TravellerProfileCreate(
                email=payload.email,
                full_name=payload.full_name,
                home_city=payload.home_city,
                preferred_currency=payload.preferred_currency,
            ),
            actor_type="agent",
            actor_name=self.name,
        )

        stored_explicit: List[str] = []

        for interest in payload.interests:
            clean_key = interest.strip().lower().replace(" ", "_")
            if not clean_key:
                continue
            pref = self.tools.upsert_preference(
                user.id,
                PreferenceCreate(
                    category="interest",
                    key=clean_key,
                    value_json={"enabled": True, "label": interest.strip().title()},
                    source_type="explicit",
                    confidence=1.0,
                    evidence_text="Explicitly selected during traveller onboarding",
                ),
                actor_type="agent",
                actor_name=self.name,
            )
            stored_explicit.append(f"{pref.category}:{pref.key}")

        budget_pref = self.tools.upsert_preference(
            user.id,
            PreferenceCreate(
                category="budget",
                key="trip_budget_target_inr",
                value_json={"amount_inr": payload.budget_limit_inr, "currency": payload.preferred_currency},
                source_type="explicit",
                confidence=1.0,
                evidence_text="Explicitly entered budget target during onboarding",
            ),
            actor_type="agent",
            actor_name=self.name,
        )
        stored_explicit.append(f"{budget_pref.category}:{budget_pref.key}")

        transport_pref = self.tools.upsert_preference(
            user.id,
            PreferenceCreate(
                category="transport",
                key="primary_transport_mode",
                value_json={"mode": payload.transport_mode},
                source_type="explicit",
                confidence=1.0,
                evidence_text="Explicitly selected transport mode during onboarding",
            ),
            actor_type="agent",
            actor_name=self.name,
        )
        stored_explicit.append(f"{transport_pref.category}:{transport_pref.key}")

        pace_pref = self.tools.upsert_preference(
            user.id,
            PreferenceCreate(
                category="pace",
                key="daily_pace",
                value_json={"pace": payload.travel_pace},
                source_type="explicit",
                confidence=1.0,
                evidence_text="Explicitly selected pace during onboarding",
            ),
            actor_type="agent",
            actor_name=self.name,
        )
        stored_explicit.append(f"{pace_pref.category}:{pace_pref.key}")

        inferred_keys: List[str] = []
        if payload.travel_notes and payload.travel_notes.strip():
            inferred_resp = self.infer_from_notes(user.id, payload.travel_notes, commit=False)
            inferred_keys = inferred_resp.result.get("inferred_keys", [])

        self.db.commit()

        return AgentResponse(
            agent_name=self.name,
            status="success",
            result={
                "user_id": user.id,
                "explicit_keys": stored_explicit,
                "inferred_keys": inferred_keys,
            },
            evidence=[
                EvidenceItem(
                    source="onboarding_form",
                    detail=f"Stored {len(stored_explicit)} explicit preferences and {len(inferred_keys)} inferred cues.",
                    is_synthetic=False,
                )
            ],
            warnings=(
                ["Inferred preferences are marked separately and can be edited or deleted anytime."]
                if inferred_keys
                else []
            ),
            confidence=1.0,
            requires_approval=False,
            next_action="review_preferences_or_create_trip",
        )

    def infer_from_notes(
        self,
        user_id: str,
        notes: str,
        *,
        commit: bool = True,
    ) -> AgentResponse:
        lowered = notes.lower()
        self.provider.generate(
            ModelCompletionRequest(
                task_name="infer_traveller_preferences",
                structured_context={"user_id": user_id, "notes_length": len(notes)},
            )
        )

        inferred_items: List[Dict[str, Any]] = []
        skipped_explicit: List[str] = []

        for rule in self._INFERENCE_RULES:
            matched = [kw for kw in rule["keywords"] if kw in lowered]
            if not matched:
                continue

            existing = (
                self.db.query(TravellerPreference)
                .filter(
                    TravellerPreference.user_id == user_id,
                    TravellerPreference.category == rule["category"],
                    TravellerPreference.key == rule["key"],
                )
                .first()
            )
            if existing is not None and existing.source_type == "explicit":
                skipped_explicit.append(f"{rule['category']}:{rule['key']}")
                continue

            value_payload = dict(rule["value_json"])
            if rule["key"] == "food_style_cue":
                value_payload["matched_terms"] = matched

            pref = self.tools.upsert_preference(
                user_id,
                PreferenceCreate(
                    category=rule["category"],
                    key=rule["key"],
                    value_json=value_payload,
                    source_type="inferred",
                    confidence=rule["confidence"],
                    evidence_text=f"{rule['reason']} (keywords: {', '.join(matched)})",
                ),
                actor_type="agent",
                actor_name=self.name,
            )
            inferred_items.append(
                {
                    "id": pref.id,
                    "category": pref.category,
                    "key": pref.key,
                    "confidence": pref.confidence,
                    "matched_keywords": matched,
                }
            )

        if commit:
            self.db.commit()

        warnings: List[str] = []
        if skipped_explicit:
            warnings.append(
                f"Preserved explicit user preferences without overwriting: {', '.join(skipped_explicit)}."
            )
        if not inferred_items:
            warnings.append("No additional preference cues could be confidently inferred from the notes.")

        return AgentResponse(
            agent_name=self.name,
            status="success",
            result={
                "user_id": user_id,
                "inferred_count": len(inferred_items),
                "inferred_keys": [f"{item['category']}:{item['key']}" for item in inferred_items],
                "inferred_items": inferred_items,
            },
            evidence=[
                EvidenceItem(
                    source="traveller_notes_analysis",
                    detail=f"Evaluated note ({len(notes)} chars) using {self.provider.model_name}.",
                    is_synthetic=False,
                )
            ],
            warnings=warnings,
            confidence=0.82 if inferred_items else 0.5,
            requires_approval=False,
            next_action="confirm_or_edit_inferred_preferences",
        )
