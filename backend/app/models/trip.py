from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.agent import AgentRun, AuditLog
    from app.models.budget import Budget, Expense
    from app.models.catalog import Activity, Destination, Place
    from app.models.disruption import Approval, DisruptionCase, Notification, RecoveryOption, TravelEvent
    from app.models.user import User


class Trip(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "trips"
    __table_args__ = (
        CheckConstraint("duration_days > 0", name="trip_duration_positive"),
        CheckConstraint("traveller_count > 0", name="trip_traveller_count_positive"),
        CheckConstraint("budget_limit_inr >= 0", name="trip_budget_non_negative"),
        CheckConstraint("end_date >= start_date", name="trip_dates_valid"),
        CheckConstraint(
            "status IN ('draft', 'planned', 'active', 'disrupted', 'completed', 'archived')",
            name="trip_status_valid",
        ),
    )

    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    destination_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("destinations.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="draft", index=True, nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    duration_days: Mapped[int] = mapped_column(Integer, nullable=False)
    traveller_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    budget_limit_inr: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    active_version_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey(
            "itinerary_versions.id",
            name="fk_trips_active_version_id",
            use_alter=True,
            ondelete="SET NULL",
        ),
        nullable=True,
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    user: Mapped["User"] = relationship(back_populates="trips")
    destination: Mapped["Destination"] = relationship(back_populates="trips")
    members: Mapped[List["TripMember"]] = relationship(
        back_populates="trip",
        cascade="all, delete-orphan",
    )
    versions: Mapped[List["ItineraryVersion"]] = relationship(
        back_populates="trip",
        foreign_keys="ItineraryVersion.trip_id",
        cascade="all, delete-orphan",
    )
    budget: Mapped[Optional["Budget"]] = relationship(
        back_populates="trip",
        uselist=False,
        cascade="all, delete-orphan",
    )
    expenses: Mapped[List["Expense"]] = relationship(
        back_populates="trip",
        cascade="all, delete-orphan",
    )
    travel_events: Mapped[List["TravelEvent"]] = relationship(
        back_populates="trip",
        cascade="all, delete-orphan",
    )
    disruption_cases: Mapped[List["DisruptionCase"]] = relationship(
        back_populates="trip",
        cascade="all, delete-orphan",
    )
    approvals: Mapped[List["Approval"]] = relationship(
        back_populates="trip",
        cascade="all, delete-orphan",
    )
    notifications: Mapped[List["Notification"]] = relationship(
        back_populates="trip",
        cascade="all, delete-orphan",
    )
    agent_runs: Mapped[List["AgentRun"]] = relationship(back_populates="trip")
    audit_logs: Mapped[List["AuditLog"]] = relationship(back_populates="trip")


class TripMember(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "trip_members"
    __table_args__ = (
        CheckConstraint("role IN ('lead', 'traveller', 'companion')", name="trip_member_role_valid"),
    )

    trip_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("trips.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    role: Mapped[str] = mapped_column(String(40), default="traveller", nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    trip: Mapped["Trip"] = relationship(back_populates="members")
    user: Mapped[Optional["User"]] = relationship(back_populates="trip_memberships")


class ItineraryVersion(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "itinerary_versions"
    __table_args__ = (
        UniqueConstraint("trip_id", "version_number", name="uq_itinerary_version_number"),
        CheckConstraint("version_number > 0", name="itinerary_version_num_positive"),
        CheckConstraint(
            "status IN ('draft', 'proposed', 'approved', 'superseded', 'rejected')",
            name="itinerary_version_status_valid",
        ),
        Index("ix_itinerary_versions_trip_status", "trip_id", "status"),
    )

    trip_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("trips.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    parent_version_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("itinerary_versions.id", ondelete="SET NULL"),
        nullable=True,
    )
    status: Mapped[str] = mapped_column(String(30), default="draft", nullable=False)
    change_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by_agent: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    total_estimated_cost_inr: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("0.00"),
        nullable=False,
    )
    is_locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    trip: Mapped["Trip"] = relationship(
        back_populates="versions",
        foreign_keys=[trip_id],
    )
    days: Mapped[List["ItineraryDay"]] = relationship(
        back_populates="version",
        cascade="all, delete-orphan",
    )
    items: Mapped[List["ItineraryItem"]] = relationship(
        back_populates="version",
        cascade="all, delete-orphan",
    )
    recovery_options: Mapped[List["RecoveryOption"]] = relationship(
        back_populates="proposed_version"
    )
    approvals: Mapped[List["Approval"]] = relationship(back_populates="proposed_version")


class ItineraryDay(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "itinerary_days"
    __table_args__ = (
        UniqueConstraint("version_id", "day_number", name="uq_itinerary_day_number"),
        CheckConstraint("day_number > 0", name="itinerary_day_number_positive"),
    )

    trip_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("trips.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    version_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("itinerary_versions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    day_number: Mapped[int] = mapped_column(Integer, nullable=False)
    date: Mapped[date] = mapped_column(Date, nullable=False)
    theme: Mapped[Optional[str]] = mapped_column(String(180), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    version: Mapped["ItineraryVersion"] = relationship(back_populates="days")
    items: Mapped[List["ItineraryItem"]] = relationship(
        back_populates="day",
        cascade="all, delete-orphan",
    )


class ItineraryItem(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "itinerary_items"
    __table_args__ = (
        CheckConstraint("travel_time_minutes >= 0", name="item_travel_time_non_negative"),
        CheckConstraint("estimated_cost_inr >= 0", name="item_cost_non_negative"),
        CheckConstraint(
            "item_type IN ('flight', 'hotel', 'activity', 'meal', 'transit', 'buffer')",
            name="item_type_valid",
        ),
        CheckConstraint(
            "status IN ('scheduled', 'affected', 'rescheduled', 'cancelled', 'completed')",
            name="item_status_valid",
        ),
        CheckConstraint(
            "booking_status IN ('unbooked_plan', 'synthetic_reserved', 'user_confirmed', 'cancelled')",
            name="item_booking_status_valid",
        ),
        Index("ix_itinerary_items_day_sort", "itinerary_day_id", "sort_order"),
    )

    trip_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("trips.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    version_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("itinerary_versions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    itinerary_day_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("itinerary_days.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    activity_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("activities.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    place_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("places.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    item_type: Mapped[str] = mapped_column(String(40), default="activity", nullable=False)
    start_time: Mapped[str] = mapped_column(String(10), nullable=False)
    end_time: Mapped[str] = mapped_column(String(10), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    travel_time_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estimated_cost_inr: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("0.00"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(String(30), default="scheduled", nullable=False)
    booking_status: Mapped[str] = mapped_column(String(40), default="unbooked_plan", nullable=False)
    rationale: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    version: Mapped["ItineraryVersion"] = relationship(back_populates="items")
    day: Mapped["ItineraryDay"] = relationship(back_populates="items")
    activity: Mapped[Optional["Activity"]] = relationship(back_populates="itinerary_items")
    place: Mapped[Optional["Place"]] = relationship(back_populates="itinerary_items")
    expenses: Mapped[List["Expense"]] = relationship(back_populates="itinerary_item")
