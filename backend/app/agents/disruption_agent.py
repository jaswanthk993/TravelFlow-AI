"""Agent 4: Disruption Monitoring Agent and registered disruption tools."""

import json
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import (
    AuditLog,
    DisruptionCase,
    ItineraryDay,
    ItineraryItem,
    Notification,
    TravelEvent,
    Trip,
)
from app.planning.scheduler import parse_hhmm_to_minutes
from app.providers.base import BaseModelProvider, ModelCompletionRequest, get_model_provider
from app.schemas.agent import AgentResponse, EvidenceItem
from app.schemas.disruption import (
    AffectedItemSummary,
    ManualDisruptionRequest,
    SimulateFlightDisruptionRequest,
)


MAX_NOTICE_BYTES = 256 * 1024


class DisruptionToolBox:
    """Registered tools for recording travel events, impact cases, and alerts."""

    def __init__(self, db: Session):
        self.db = db

    def record_travel_event(
        self,
        *,
        trip: Trip,
        event_type: str,
        provider_ref: Optional[str],
        title: str,
        description: str,
        status: str,
        source_kind: str,
        raw_payload: Dict[str, Any],
        evidence_summary: str,
        is_synthetic: bool,
    ) -> TravelEvent:
        event = TravelEvent(
            trip_id=trip.id,
            event_type=event_type,
            provider_ref=provider_ref,
            title=title,
            description=description,
            status=status,
            scheduled_at=datetime.now(timezone.utc),
            source_kind=source_kind,
            raw_payload_json=raw_payload,
            evidence_summary=evidence_summary,
            is_synthetic=is_synthetic,
        )
        self.db.add(event)
        self.db.flush()

        self.db.add(
            AuditLog(
                user_id=trip.user_id,
                trip_id=trip.id,
                actor_type="agent",
                actor_name="disruption_monitoring_agent",
                action="record_travel_event",
                entity_type="travel_events",
                entity_id=event.id,
                source_label=source_kind,
                evidence_json={"provider_ref": provider_ref, "is_synthetic": is_synthetic},
                after_state_json={"title": title, "status": status},
            )
        )
        return event

    def create_disruption_case(
        self,
        *,
        trip: Trip,
        event: TravelEvent,
        severity: str,
        summary: str,
        affected_items: List[AffectedItemSummary],
        impact_analysis: Dict[str, Any],
    ) -> DisruptionCase:
        case = DisruptionCase(
            trip_id=trip.id,
            travel_event_id=event.id,
            severity=severity,
            status="detected",
            summary=summary,
            affected_item_ids_json=[item.item_id for item in affected_items],
            impact_analysis_json=impact_analysis,
        )
        self.db.add(case)
        self.db.flush()

        # Update trip status to disrupted without mutating the confirmed itinerary version
        trip.status = "disrupted"

        source_note = (
            "Simulated Synthetic Event"
            if event.source_kind == "synthetic"
            else "Manual Entry"
            if event.source_kind == "manual_input"
            else "Uploaded Notice"
        )
        self.db.add(
            Notification(
                user_id=trip.user_id,
                trip_id=trip.id,
                category="disruption",
                severity="critical" if severity in ("high", "critical") else "warning",
                title=f"Disruption Detected ({source_note}): {event.title}",
                message=summary,
                action_url="/replanning",
            )
        )

        self.db.add(
            AuditLog(
                user_id=trip.user_id,
                trip_id=trip.id,
                actor_type="agent",
                actor_name="disruption_monitoring_agent",
                action="create_disruption_case",
                entity_type="disruption_cases",
                entity_id=case.id,
                source_label=event.source_kind,
                evidence_json={
                    "affected_count": len(affected_items),
                    "affected_item_ids": case.affected_item_ids_json,
                    "is_synthetic": event.is_synthetic,
                },
                after_state_json={"severity": severity, "trip_status": trip.status},
            )
        )
        return case

    @staticmethod
    def parse_uploaded_notice(filename: str, raw_bytes: bytes) -> Dict[str, Any]:
        if not raw_bytes:
            raise ValueError("Uploaded notice file is empty.")
        if len(raw_bytes) > MAX_NOTICE_BYTES:
            raise ValueError("Uploaded notice exceeds 256 KB safety limit.")

        try:
            text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("Uploaded notice must be UTF-8 plain text or JSON.") from exc

        cleaned = text.strip()
        if not cleaned:
            raise ValueError("Uploaded notice contains only whitespace.")

        parsed_json: Optional[Dict[str, Any]] = None
        if filename.lower().endswith(".json") or cleaned.startswith("{"):
            try:
                candidate = json.loads(cleaned)
                if isinstance(candidate, dict):
                    parsed_json = candidate
            except json.JSONDecodeError:
                parsed_json = None

        if parsed_json:
            title = str(parsed_json.get("title") or f"Uploaded Notice: {filename}")
            description = str(parsed_json.get("description") or parsed_json.get("reason") or cleaned[:400])
            provider_ref = parsed_json.get("flight_ref") or parsed_json.get("provider_ref")
            status_val = str(parsed_json.get("status") or "cancelled").lower()
            day_num = parsed_json.get("day_number")
        else:
            title = f"Uploaded Cancellation Notice ({filename})"
            description = cleaned[:800]
            ref_match = re.search(r"\b(SYN-[A-Z0-9]+|[A-Z]{2}\d{2,4})\b", cleaned)
            provider_ref = ref_match.group(1) if ref_match else None
            lowered = cleaned.lower()
            status_val = "delayed" if "delay" in lowered and "cancel" not in lowered else "cancelled"
            day_match = re.search(r"\bday\s*(\d+)\b", lowered)
            day_num = int(day_match.group(1)) if day_match else None

        if status_val not in ("delayed", "cancelled", "advisory"):
            status_val = "cancelled"

        return {
            "filename": filename,
            "title": title[:200],
            "description": description[:1000],
            "provider_ref": str(provider_ref)[:100] if provider_ref else None,
            "status": status_val,
            "day_number": int(day_num) if isinstance(day_num, int) and 1 <= day_num <= 14 else None,
            "raw_excerpt": cleaned[:400],
        }


class DisruptionMonitoringAgent:
    """Agent 4: Ingests synthetic, manual, and uploaded travel disruptions and finds affected items."""

    name = "disruption_monitoring_agent"

    def __init__(self, db: Session, model_provider: Optional[BaseModelProvider] = None):
        self.db = db
        self.tools = DisruptionToolBox(db)
        settings = get_settings()
        self.provider = model_provider or get_model_provider(settings.model_provider)

    def _find_affected_items(
        self,
        trip: Trip,
        *,
        provider_ref: Optional[str],
        status_val: str,
        delay_minutes: int,
        day_number: Optional[int],
        keywords_text: str,
    ) -> List[AffectedItemSummary]:
        if not trip.active_version_id:
            return []

        rows = (
            self.db.query(ItineraryItem, ItineraryDay)
            .join(ItineraryDay, ItineraryItem.itinerary_day_id == ItineraryDay.id)
            .filter(
                ItineraryItem.version_id == trip.active_version_id,
                ItineraryItem.status != "cancelled",
            )
            .order_by(ItineraryDay.day_number.asc(), ItineraryItem.start_time.asc())
            .all()
        )

        affected: List[AffectedItemSummary] = []
        lowered_text = keywords_text.lower()
        ref_lower = (provider_ref or "").lower()

        # Check if an arrival flight is disrupted (impacts Day 1 arrival, check-in, and afternoon blocks)
        is_arrival_flight = (
            "ek501" in ref_lower
            or "arrival" in lowered_text
            or (ref_lower == "" and day_number == 1 and "flight" in lowered_text)
        )
        is_return_flight = "ek502" in ref_lower or "return" in lowered_text or "departure" in lowered_text

        for item, day in rows:
            item_lower = item.title.lower()
            matched = False

            if ref_lower and ref_lower in item_lower:
                matched = True
            elif is_arrival_flight and day.day_number == 1:
                cutoff = 21 * 60 if status_val == "cancelled" else 9 * 60 + 45 + delay_minutes + 60
                if parse_hhmm_to_minutes(item.start_time) <= cutoff:
                    matched = True
            elif is_return_flight and day.day_number == trip.duration_days:
                if item.item_type == "flight" or parse_hhmm_to_minutes(item.start_time) >= 15 * 60:
                    matched = True
            elif day_number is not None and day.day_number == day_number:
                matched = True
            else:
                # Keyword overlap check against item title (excluding short generic words)
                tokens = [tok for tok in re.findall(r"[a-z]{4,}", item_lower) if tok not in ("synthetic", "dubai")]
                if any(tok in lowered_text for tok in tokens):
                    matched = True

            if matched:
                affected.append(
                    AffectedItemSummary(
                        item_id=item.id,
                        day_number=day.day_number,
                        title=item.title,
                        item_type=item.item_type,
                        start_time=item.start_time,
                        end_time=item.end_time,
                        estimated_cost_inr=float(item.estimated_cost_inr),
                    )
                )

        # Fallback: if disruption mentions cancellation/weather without specific tokens, flag Day 1/2 outdoor or active blocks
        if not affected and rows:
            target_day = day_number or 1
            for item, day in rows:
                if day.day_number == target_day:
                    affected.append(
                        AffectedItemSummary(
                            item_id=item.id,
                            day_number=day.day_number,
                            title=item.title,
                            item_type=item.item_type,
                            start_time=item.start_time,
                            end_time=item.end_time,
                            estimated_cost_inr=float(item.estimated_cost_inr),
                        )
                    )

        return affected

    def _analyze_and_persist(
        self,
        *,
        trip: Trip,
        event_type: str,
        provider_ref: Optional[str],
        title: str,
        description: str,
        status_val: str,
        source_kind: str,
        severity: str,
        is_synthetic: bool,
        delay_minutes: int,
        day_number: Optional[int],
        raw_payload: Dict[str, Any],
    ) -> Tuple[DisruptionCase, TravelEvent, List[AffectedItemSummary], AgentResponse]:
        self.provider.generate(
            ModelCompletionRequest(
                task_name="analyze_travel_disruption",
                structured_context={
                    "trip_id": trip.id,
                    "source_kind": source_kind,
                    "status": status_val,
                    "provider_ref": provider_ref,
                },
            )
        )

        affected_items = self._find_affected_items(
            trip,
            provider_ref=provider_ref,
            status_val=status_val,
            delay_minutes=delay_minutes,
            day_number=day_number,
            keywords_text=f"{title} {description} {provider_ref or ''}",
        )

        source_disclosure = (
            "SYNTHETIC SIMULATION — Not live airline telemetry."
            if is_synthetic
            else f"USER-SUPPLIED ({source_kind.replace('_', ' ').upper()}) — Verify with carrier if applicable."
        )

        event = self.tools.record_travel_event(
            trip=trip,
            event_type=event_type,
            provider_ref=provider_ref,
            title=title,
            description=description,
            status=status_val,
            source_kind=source_kind,
            raw_payload=raw_payload,
            evidence_summary=source_disclosure,
            is_synthetic=is_synthetic,
        )

        affected_days = sorted({item.day_number for item in affected_items})
        summary = (
            f"{title} ({status_val}). Identified {len(affected_items)} affected itinerary item(s) "
            f"across Day(s) {', '.join(map(str, affected_days)) if affected_days else 'N/A'}. "
            f"[{source_disclosure}]"
        )
        impact_analysis = {
            "affected_count": len(affected_items),
            "affected_days": affected_days,
            "delay_minutes": delay_minutes,
            "source_kind": source_kind,
            "is_synthetic": is_synthetic,
            "source_disclosure": source_disclosure,
            "affected_items": [item.model_dump() for item in affected_items],
        }

        case = self.tools.create_disruption_case(
            trip=trip,
            event=event,
            severity=severity,
            summary=summary,
            affected_items=affected_items,
            impact_analysis=impact_analysis,
        )
        self.db.commit()

        resp = AgentResponse(
            agent_name=self.name,
            status="success",
            result={
                "disruption_case_id": case.id,
                "travel_event_id": event.id,
                "affected_count": len(affected_items),
                "affected_days": affected_days,
                "source_kind": source_kind,
                "is_synthetic": is_synthetic,
            },
            evidence=[
                EvidenceItem(
                    source=source_kind,
                    detail=source_disclosure,
                    is_synthetic=is_synthetic,
                )
            ],
            warnings=[
                "Original itinerary remains preserved and untouched until you approve a replanned version."
            ],
            confidence=0.9 if affected_items else 0.65,
            requires_approval=False,
            next_action="generate_recovery_options",
        )
        return case, event, affected_items, resp

    def simulate_flight_disruption(
        self,
        trip: Trip,
        payload: SimulateFlightDisruptionRequest,
    ) -> Tuple[DisruptionCase, TravelEvent, List[AffectedItemSummary], AgentResponse]:
        title = (
            f"Simulated Flight {payload.flight_ref} {payload.status.title()}"
        )
        return self._analyze_and_persist(
            trip=trip,
            event_type="flight_status",
            provider_ref=payload.flight_ref,
            title=title,
            description=payload.reason,
            status_val=payload.status,
            source_kind="synthetic",
            severity="critical" if payload.status == "cancelled" else "high",
            is_synthetic=True,
            delay_minutes=payload.delay_minutes,
            day_number=1 if "501" in payload.flight_ref else trip.duration_days,
            raw_payload=payload.model_dump(),
        )

    def ingest_manual_disruption(
        self,
        trip: Trip,
        payload: ManualDisruptionRequest,
    ) -> Tuple[DisruptionCase, TravelEvent, List[AffectedItemSummary], AgentResponse]:
        return self._analyze_and_persist(
            trip=trip,
            event_type=payload.event_type,
            provider_ref=payload.provider_ref,
            title=payload.title.strip(),
            description=payload.description.strip(),
            status_val=payload.status,
            source_kind="manual_input",
            severity=payload.severity,
            is_synthetic=False,
            delay_minutes=240 if payload.status == "delayed" else 360,
            day_number=payload.day_number,
            raw_payload=payload.model_dump(),
        )

    def ingest_uploaded_notice(
        self,
        trip: Trip,
        *,
        filename: str,
        raw_bytes: bytes,
    ) -> Tuple[DisruptionCase, TravelEvent, List[AffectedItemSummary], AgentResponse]:
        parsed = self.tools.parse_uploaded_notice(filename, raw_bytes)
        return self._analyze_and_persist(
            trip=trip,
            event_type="uploaded_notice",
            provider_ref=parsed["provider_ref"],
            title=parsed["title"],
            description=parsed["description"],
            status_val=parsed["status"],
            source_kind="uploaded_document",
            severity="critical" if parsed["status"] == "cancelled" else "high",
            is_synthetic=False,
            delay_minutes=360,
            day_number=parsed["day_number"],
            raw_payload=parsed,
        )
