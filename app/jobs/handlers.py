from collections.abc import Awaitable, Callable
from datetime import date

from sqlalchemy.orm import Session

from app.channels.feishu import FeishuChannelAdapter
from app.services.delivery_service import deliver_nightly_learning
from app.services.digest_service import deliver_quick_awareness_digest
from app.services.completion_notification_service import notify_processing_completed
from app.services.telemetry import record_trace
from app.orchestration.factory import build_content_pipeline
from app.settings import get_settings

JobHandler = Callable[[Session, dict], Awaitable[None]]


async def handle_echo(session: Session, payload: dict) -> None:
    record_trace(
        session,
        stage="execution",
        event_type="echo_job_completed",
        input_summary=str(payload),
        output_summary="Echo job completed",
    )


async def handle_process_link(session: Session, payload: dict) -> None:
    pipeline = build_content_pipeline(get_settings())
    outcome = await pipeline.process_text(
        session,
        user_id=str(payload["user_id"]),
        text=str(payload["text"]),
    )
    if not outcome.handled:
        raise ValueError("process_link Job did not contain a supported URL.")
    settings = get_settings()
    channel = FeishuChannelAdapter(settings, _ignore_message)
    await notify_processing_completed(
        session,
        user_id=str(payload["user_id"]),
        chat_id=str(payload["chat_id"]),
        content_id=outcome.content_id,
        send_text=channel.send_text,
    )


async def handle_nightly_learning_delivery(session: Session, payload: dict) -> None:
    settings = get_settings()
    channel = FeishuChannelAdapter(settings, _ignore_message)
    await deliver_nightly_learning(
        session,
        user_id=str(payload["user_id"]),
        chat_id=str(payload["chat_id"]),
        delivery_date=date.fromisoformat(str(payload["delivery_date"])),
        send_text=channel.send_text,
        send_card=channel.send_card,
    )


async def handle_quick_awareness_digest(session: Session, payload: dict) -> None:
    settings = get_settings()
    channel = FeishuChannelAdapter(settings, _ignore_message)
    await deliver_quick_awareness_digest(
        session,
        user_id=str(payload["user_id"]),
        chat_id=str(payload["chat_id"]),
        delivery_date=date.fromisoformat(str(payload["delivery_date"])),
        send_text=channel.send_text,
    )


async def _ignore_message(_) -> None:
    return None


HANDLERS: dict[str, JobHandler] = {
    "echo": handle_echo,
    "process_link": handle_process_link,
    "nightly_learning_delivery": handle_nightly_learning_delivery,
    "quick_awareness_digest": handle_quick_awareness_digest,
}


async def dispatch_job(session: Session, job_type: str, payload: dict) -> None:
    try:
        handler = HANDLERS[job_type]
    except KeyError as error:
        raise ValueError(f"Unsupported job type: {job_type}") from error
    await handler(session, payload)
