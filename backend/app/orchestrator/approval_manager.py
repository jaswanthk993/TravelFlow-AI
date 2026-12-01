"""Approval Manager enforcing human-in-the-loop sign-off for consequential changes."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models import Approval, AuditLog, Notification, Trip


class ApprovalManager:
    """Creates, queries, and resolves pending human approvals."""

    def __init__(self, db: Session):
        self.db = db

    def request_approval(
        self,
        *,
        trip: Trip,
        action_type: str,
        title: str,
        description: str,
        requested_by_agent: str,
        disruption_case_id: Optional[str] = None,
        recovery_option_id: Optional[str] = None,
        proposed_version_id: Optional[str] = None,
        payload: Optional[Dict[str, Any]] = None,
    ) -> Approval:
        approval = Approval(
            trip_id=trip.id,
            disruption_case_id=disruption_case_id,
            recovery_option_id=recovery_option_id,
            proposed_version_id=proposed_version_id,
            action_type=action_type,
            title=title,
            description=description,
            requested_by_agent=requested_by_agent,
            status="pending",
            payload_json=payload or {},
        )
        self.db.add(approval)
        self.db.flush()

        self.db.add(
            Notification(
                user_id=trip.user_id,
                trip_id=trip.id,
                category="approval",
                severity="warning",
                title=f"Approval Required: {title}",
                message=description,
                action_url="/approvals",
            )
        )
        self.db.add(
            AuditLog(
                user_id=trip.user_id,
                trip_id=trip.id,
                actor_type="agent",
                actor_name=requested_by_agent,
                action="request_approval",
                entity_type="approvals",
                entity_id=approval.id,
                source_label="approval_gate",
                evidence_json={"action_type": action_type, "proposed_version_id": proposed_version_id},
            )
        )
        return approval

    def list_approvals(
        self,
        *,
        trip_id: Optional[str] = None,
        status: Optional[str] = None,
    ) -> List[Approval]:
        query = self.db.query(Approval)
        if trip_id:
            query = query.filter(Approval.trip_id == trip_id)
        if status:
            query = query.filter(Approval.status == status)
        return query.order_by(Approval.created_at.desc()).all()

    def mark_decision(
        self,
        approval: Approval,
        *,
        decision: str,
        decision_note: Optional[str] = None,
    ) -> Approval:
        if approval.status != "pending":
            raise ValueError(f"Approval '{approval.id}' has already been '{approval.status}'.")
        if decision not in ("approved", "rejected"):
            raise ValueError("Decision must be 'approved' or 'rejected'.")

        before_status = approval.status
        approval.status = decision
        approval.decision_note = decision_note
        approval.decided_at = datetime.now(timezone.utc)
        self.db.flush()

        self.db.add(
            AuditLog(
                trip_id=approval.trip_id,
                actor_type="user",
                actor_name="traveller",
                action=f"approval_{decision}",
                entity_type="approvals",
                entity_id=approval.id,
                source_label="human_decision",
                evidence_json={"decision_note": decision_note},
                before_state_json={"status": before_status},
                after_state_json={"status": decision},
            )
        )
        return approval
