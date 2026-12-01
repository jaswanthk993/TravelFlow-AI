from datetime import datetime
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from sqlalchemy import Boolean, CheckConstraint, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.types import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now

if TYPE_CHECKING:
    from app.models.trip import Trip
    from app.models.user import User


class AgentRun(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "agent_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('running', 'awaiting_approval', 'completed', 'failed')",
            name="agent_run_status_valid",
        ),
    )

    trip_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("trips.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    user_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    trigger_type: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    user_request: Mapped[str] = mapped_column(Text, nullable=False)
    orchestrator_plan_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="running", index=True, nullable=False)
    final_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    trip: Mapped[Optional["Trip"]] = relationship(back_populates="agent_runs")
    user: Mapped[Optional["User"]] = relationship(back_populates="agent_runs")
    tasks: Mapped[List["AgentTask"]] = relationship(
        back_populates="agent_run",
        cascade="all, delete-orphan",
    )
    audit_logs: Mapped[List["AuditLog"]] = relationship(back_populates="agent_run")


class AgentTask(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "agent_tasks"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'running', 'completed', 'failed', 'awaiting_approval')",
            name="agent_task_status_valid",
        ),
        Index("ix_agent_tasks_run_order", "agent_run_id", "sequence_order"),
    )

    agent_run_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("agent_runs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    agent_name: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    task_name: Mapped[str] = mapped_column(String(120), nullable=False)
    sequence_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False)
    input_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    output_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    evidence_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    warnings_json: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    agent_run: Mapped["AgentRun"] = relationship(back_populates="tasks")


class AuditLog(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        CheckConstraint(
            "actor_type IN ('user', 'agent', 'orchestrator', 'system')",
            name="audit_actor_type_valid",
        ),
        Index("ix_audit_logs_entity", "entity_type", "entity_id"),
    )

    user_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    trip_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("trips.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    agent_run_id: Mapped[Optional[str]] = mapped_column(
        String(36),
        ForeignKey("agent_runs.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    actor_type: Mapped[str] = mapped_column(String(30), nullable=False)
    actor_name: Mapped[str] = mapped_column(String(100), nullable=False)
    action: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    entity_type: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    entity_id: Mapped[Optional[str]] = mapped_column(String(64), index=True, nullable=True)
    source_label: Mapped[str] = mapped_column(String(60), default="application", nullable=False)
    evidence_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    before_state_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    after_state_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    user: Mapped[Optional["User"]] = relationship(back_populates="audit_logs")
    trip: Mapped[Optional["Trip"]] = relationship(back_populates="audit_logs")
    agent_run: Mapped[Optional["AgentRun"]] = relationship(back_populates="audit_logs")
