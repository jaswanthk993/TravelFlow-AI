from typing import TYPE_CHECKING, Any, Dict, List, Optional

from sqlalchemy import Boolean, CheckConstraint, Float, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.types import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.agent import AgentRun, AuditLog
    from app.models.disruption import Notification
    from app.models.trip import Trip, TripMember


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    home_city: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    preferred_currency: Mapped[str] = mapped_column(String(10), default="INR", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    preferences: Mapped[List["TravellerPreference"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
    trips: Mapped[List["Trip"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
    trip_memberships: Mapped[List["TripMember"]] = relationship(back_populates="user")
    notifications: Mapped[List["Notification"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
    agent_runs: Mapped[List["AgentRun"]] = relationship(back_populates="user")
    audit_logs: Mapped[List["AuditLog"]] = relationship(back_populates="user")


class TravellerPreference(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "traveller_preferences"
    __table_args__ = (
        UniqueConstraint("user_id", "category", "key", name="uq_pref_user_cat_key"),
        CheckConstraint("source_type IN ('explicit', 'inferred')", name="pref_source_type"),
        CheckConstraint("confidence >= 0.0 AND confidence <= 1.0", name="pref_confidence_range"),
        Index("ix_traveller_preferences_user_category", "user_id", "category"),
    )

    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    category: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    key: Mapped[str] = mapped_column(String(100), nullable=False)
    value_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    source_type: Mapped[str] = mapped_column(String(30), default="explicit", nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    evidence_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    user: Mapped["User"] = relationship(back_populates="preferences")
