"""Telemetry event persistence and real-time WebSocket broadcasting."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.enums import AlertSeverity, TelemetryEventType
from app.core.events import event_hub
from app.db.models import TelemetryEvent


def record_telemetry(
    db: Session,
    event_type: TelemetryEventType,
    message: str,
    *,
    severity: AlertSeverity = AlertSeverity.INFO,
    floor_id: Optional[int] = None,
    slot_id: Optional[int] = None,
    gate_id: Optional[int] = None,
    ticket_code: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
    broadcast: bool = True,
) -> TelemetryEvent:
    """Persist a telemetry/audit record and publish it to live WebSocket listeners."""
    event = TelemetryEvent(
        event_type=event_type,
        severity=severity,
        floor_id=floor_id,
        slot_id=slot_id,
        gate_id=gate_id,
        ticket_code=ticket_code,
        message=message,
        metadata_json=json.dumps(metadata) if metadata else None,
    )
    db.add(event)
    db.flush()

    if broadcast:
        event_hub.broadcast_sync(
            event_type.value,
            {
                "id": event.id,
                "severity": severity.value,
                "floor_id": floor_id,
                "slot_id": slot_id,
                "gate_id": gate_id,
                "ticket_code": ticket_code,
                "message": message,
                "metadata": metadata or {},
            },
        )
    return event


def list_telemetry_events(
    db: Session,
    limit: int = 50,
    severity: Optional[AlertSeverity] = None,
    floor_id: Optional[int] = None,
) -> List[TelemetryEvent]:
    """Return recent telemetry events filtered optionally by severity or floor."""
    stmt = select(TelemetryEvent)
    if severity is not None:
        stmt = stmt.where(TelemetryEvent.severity == severity)
    if floor_id is not None:
        stmt = stmt.where(TelemetryEvent.floor_id == floor_id)
    stmt = stmt.order_by(desc(TelemetryEvent.created_at), desc(TelemetryEvent.id)).limit(limit)
    return list(db.scalars(stmt).all())
