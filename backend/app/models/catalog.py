from decimal import Decimal
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from sqlalchemy import Boolean, CheckConstraint, Float, ForeignKey, Index, Integer, Numeric, String, Text
from sqlalchemy.types import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.trip import ItineraryItem, Trip


class Destination(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "destinations"
    __table_args__ = (
        CheckConstraint("latitude >= -90.0 AND latitude <= 90.0", name="dest_lat_range"),
        CheckConstraint("longitude >= -180.0 AND longitude <= 180.0", name="dest_lon_range"),
    )

    name: Mapped[str] = mapped_column(String(150), index=True, nullable=False)
    country: Mapped[str] = mapped_column(String(120), nullable=False)
    city: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    currency: Mapped[str] = mapped_column(String(10), default="AED", nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    places: Mapped[List["Place"]] = relationship(
        back_populates="destination",
        cascade="all, delete-orphan",
    )
    activities: Mapped[List["Activity"]] = relationship(
        back_populates="destination",
        cascade="all, delete-orphan",
    )
    trips: Mapped[List["Trip"]] = relationship(back_populates="destination")


class Place(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "places"
    __table_args__ = (
        CheckConstraint("latitude >= -90.0 AND latitude <= 90.0", name="place_lat_range"),
        CheckConstraint("longitude >= -180.0 AND longitude <= 180.0", name="place_lon_range"),
        CheckConstraint("average_visit_minutes > 0", name="place_visit_minutes_positive"),
        Index("ix_places_dest_category", "destination_id", "category"),
    )

    destination_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("destinations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(180), index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    address: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    opening_hours_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    average_visit_minutes: Mapped[int] = mapped_column(Integer, default=90, nullable=False)
    estimated_cost_inr: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("0.00"),
        nullable=False,
    )
    rating: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    tags_json: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    data_source: Mapped[str] = mapped_column(
        String(100),
        default="synthetic_dubai_dataset",
        nullable=False,
    )

    destination: Mapped["Destination"] = relationship(back_populates="places")
    activities: Mapped[List["Activity"]] = relationship(
        back_populates="place",
        cascade="all, delete-orphan",
    )
    itinerary_items: Mapped[List["ItineraryItem"]] = relationship(back_populates="place")


class Activity(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "activities"
    __table_args__ = (
        CheckConstraint("duration_minutes > 0", name="activity_duration_positive"),
        CheckConstraint("estimated_cost_inr >= 0", name="activity_cost_non_negative"),
        Index("ix_activities_dest_category", "destination_id", "category"),
    )

    destination_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("destinations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    place_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("places.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    category: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    estimated_cost_inr: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("0.00"),
        nullable=False,
    )
    open_time: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    close_time: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    best_time_slot: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    indoor: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    booking_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    evidence_source: Mapped[str] = mapped_column(
        String(120),
        default="synthetic_dubai_catalog",
        nullable=False,
    )

    destination: Mapped["Destination"] = relationship(back_populates="activities")
    place: Mapped["Place"] = relationship(back_populates="activities")
    itinerary_items: Mapped[List["ItineraryItem"]] = relationship(back_populates="activity")
