from sqlalchemy.orm import Session

from app.models.audit import AuditEvent
from app.models.trace import TraceEvent


def record_trace(
    session: Session,
    *,
    stage: str,
    event_type: str,
    trace_id: str | None = None,
    input_summary: str = "",
    output_summary: str = "",
    metadata: dict | None = None,
    latency_ms: int = 0,
    cost: float = 0.0,
) -> TraceEvent:
    event = TraceEvent(
        stage=stage,
        event_type=event_type,
        input_summary=input_summary,
        output_summary=output_summary,
        metadata_json=metadata or {},
        latency_ms=latency_ms,
        cost=cost,
    )
    if trace_id:
        event.trace_id = trace_id
    session.add(event)
    return event


def record_audit(
    session: Session,
    *,
    action: str,
    actor: str = "system",
    entity_type: str = "",
    entity_id: str = "",
    reason: str = "",
    metadata: dict | None = None,
) -> AuditEvent:
    event = AuditEvent(
        action=action,
        actor=actor,
        entity_type=entity_type,
        entity_id=entity_id,
        reason=reason,
        metadata_json=metadata or {},
    )
    session.add(event)
    return event
