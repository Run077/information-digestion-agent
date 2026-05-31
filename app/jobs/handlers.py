from collections.abc import Callable

from sqlalchemy.orm import Session

from app.services.telemetry import record_trace

JobHandler = Callable[[Session, dict], None]


def handle_echo(session: Session, payload: dict) -> None:
    record_trace(
        session,
        stage="execution",
        event_type="echo_job_completed",
        input_summary=str(payload),
        output_summary="Echo job completed",
    )


HANDLERS: dict[str, JobHandler] = {
    "echo": handle_echo,
}


def dispatch_job(session: Session, job_type: str, payload: dict) -> None:
    try:
        handler = HANDLERS[job_type]
    except KeyError as error:
        raise ValueError(f"Unsupported job type: {job_type}") from error
    handler(session, payload)
