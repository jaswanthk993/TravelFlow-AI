from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, Numeric, String
from sqlalchemy.types import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.trip import ItineraryItem, Trip


class Budget(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "budgets"
    __table_args__ = (
        CheckConstraint("total_budget_inr >= 0", name="budget_total_non_negative"),
        CheckConstraint("estimated_total_inr >= 0", name="budget_estimated_non_negative"),
        CheckConstraint("actual_spent_inr >= 0", name="budget_actual_non_negative"),
        CheckConstraint(
            "alert_threshold_pct >= 1 AND alert_threshold_pct <= 100",
            name="budget_alert_pct_valid",
        ),
    )

    trip_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("trips.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    currency: Mapped[str] = mapped_column(String(10), default="INR", nullable=False)
    total_budget_inr: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    estimated_total_inr: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("0.00"),
        nullable=False,
    )
    actual_spent_inr: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        default=Decimal("0.00"),
        nullable=False,
    )
    category_allocations_json: Mapped[Dict[str, Any]] = mapped_column(
        JSON,
        default=dict,
        nullable=False,
    )
    alert_threshold_pct: Mapped[int] = mapped_column(Integer, default=85, nullable=False)

    trip: Mapped["Trip"] = relationship(back_populates="budget")
    expenses: Mapped[List["Expense"]] = relationship(
        back_populates="budget",
        cascade="all, delete-orphan",
    )


class Expense(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "expenses"
    __table_args__ = (
        CheckConstraint("amount_inr >= 0", name="expense_amount_non_negative"),
        CheckConstraint("expense_type IN ('estimated', 'actual')", name="expense_type_valid"),
        Index("ix_expenses_trip_category", "trip_id", "category"),
    )

    trip_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("trips.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    budget_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("budgets.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    itinerary_item_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("itinerary_items.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    category: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    amount_inr: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    expense_type: Mapped[str] = mapped_column(String(20), default="estimated", nullable=False)
    incurred_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    trip: Mapped["Trip"] = relationship(back_populates="expenses")
    budget: Mapped["Budget"] = relationship(back_populates="expenses")
    itinerary_item: Mapped[Optional["ItineraryItem"]] = relationship(back_populates="expenses")
