from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.types import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.trip import ItineraryVersion, Trip
    from app.models.user import User


class TravelEvent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "travel_events"
    __table_args__ = (
        CheckConstraint(
            "source_kind IN ('synthetic', 'manual_input', 'uploaded_document', 'verified_live')",
            name="travel_event_source_kind_valid",
        ),
        CheckConstraint(
            "status IN ('on_time', 'delayed', 'cancelled', 'rescheduled', 'advisory')",
            name="travel_event_status_valid",
        ),
        Index("ix_travel_events_trip_type", "trip_id", "event_type"),
    )

    trip_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("trips.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    event_type: Mapped[str] = mapped_column(String(50), index=True, nullable=False)
    provider_ref: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    scheduled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    source_kind: Mapped[str] = mapped_column(String(30), default="synthetic", nullable=False)
    raw_payload_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    evidence_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    trip: Mapped["Trip"] = relationship(back_populates="travel_events")
    disruption_cases: Mapped[List["DisruptionCase"]] = relationship(
        back_populates="travel_event",
        cascade="all, delete-orphan",
    )


class DisruptionCase(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "disruption_cases"
    __table_args__ = (
        CheckConstraint("severity IN ('low', 'medium', 'high', 'critical')", name="disruption_severity_valid"),
        CheckConstraint(
            "status IN ('detected', 'options_generated', 'pending_approval', 'resolved', 'dismissed')",
            name="disruption_status_valid",
        ),
    )

    trip_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("trips.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    travel_event_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("travel_events.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    severity: Mapped[str] = mapped_column(String(20), default="high", nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="detected", index=True, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    affected_item_ids_json: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    impact_analysis_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    trip: Mapped["Trip"] = relationship(back_populates="disruption_cases")
    travel_event: Mapped["TravelEvent"] = relationship(back_populates="disruption_cases")
    recovery_options: Mapped[List["RecoveryOption"]] = relationship(
        back_populates="disruption_case",
        cascade="all, delete-orphan",
    )
    approvals: Mapped[List["Approval"]] = relationship(back_populates="disruption_case")


class RecoveryOption(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "recovery_options"
    __table_args__ = (
        CheckConstraint("confidence >= 0.0 AND confidence <= 1.0", name="recovery_confidence_range"),
        CheckConstraint("status IN ('proposed', 'approved', 'rejected')", name="recovery_status_valid"),
    )

    disruption_case_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("disruption_cases.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    trip_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("trips.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    proposed_version_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("itinerary_versions.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    strategy: Mapped[str] = mapped_column(String(60), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    estimated_cost_delta_inr: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("0.00"),
        nullable=False,
    )
    estimated_time_delta_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    comparison_diff_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.8, nullable=False)
    is_recommended: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="proposed", nullable=False)

    disruption_case: Mapped["DisruptionCase"] = relationship(back_populates="recovery_options")
    proposed_version: Mapped[Optional["ItineraryVersion"]] = relationship(
        back_populates="recovery_options"
    )
    approvals: Mapped[List["Approval"]] = relationship(back_populates="recovery_option")


class Approval(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "approvals"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected', 'expired')",
            name="approval_status_valid",
        ),
        Index("ix_approvals_trip_status", "trip_id", "status"),
    )

    trip_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("trips.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    disruption_case_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("disruption_cases.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    recovery_option_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("recovery_options.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    proposed_version_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("itinerary_versions.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    action_type: Mapped[str] = mapped_column(String(60), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    requested_by_agent: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="pending", index=True, nullable=False)
    decision_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    payload_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    trip: Mapped["Trip"] = relationship(back_populates="approvals")
    disruption_case: Mapped[Optional["DisruptionCase"]] = relationship(back_populates="approvals")
    recovery_option: Mapped[Optional["RecoveryOption"]] = relationship(back_populates="approvals")
    proposed_version: Mapped[Optional["ItineraryVersion"]] = relationship(back_populates="approvals")


class Notification(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint("severity IN ('info', 'warning', 'critical')", name="notification_severity_valid"),
        Index("ix_notifications_user_unread", "user_id", "is_read"),
    )

    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    trip_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("trips.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    category: Mapped[str] = mapped_column(String(40), default="info", nullable=False)
    severity: Mapped[str] = mapped_column(String(20), default="info", nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    action_url: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    user: Mapped["User"] = relationship(back_populates="notifications")
    trip: Mapped[Optional["Trip"]] = relationship(back_populates="notifications")
