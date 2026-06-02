from collections.abc import Awaitable, Callable
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.base import utc_now
from app.models.content import Content
from app.models.delivery import Delivery
from app.models.learning import LearningQuestion, LearningSession
from app.services.learning_session_service import start_session_for_content
from app.services.telemetry import record_audit, record_trace

TextSender = Callable[[str, str], Awaitable[None]]


async def deliver_nightly_learning(
    session: Session,
    *,
    user_id: str,
    chat_id: str,
    delivery_date: date,
    send_text: TextSender,
    is_test: bool = False,
) -> Delivery | None:
    delivery_type = "nightly_learning_test" if is_test else "nightly_learning"
    if not is_test:
        existing = session.scalar(
            select(Delivery).where(
                Delivery.user_id == user_id,
                Delivery.delivery_type == delivery_type,
                Delivery.delivery_date == delivery_date,
                Delivery.status == "sent",
            )
        )
        if existing:
            return None

    content = _select_eligible_content(session, user_id)
    if not content:
        return None

    session_reply = start_session_for_content(session, user_id, content.id)
    if not session_reply.session_id:
        return None
    delivery = Delivery(
        user_id=user_id,
        content_id=content.id,
        learning_session_id=session_reply.session_id,
        delivery_type=delivery_type,
        delivery_date=delivery_date,
        chat_id=chat_id,
        status="pending",
        payload_json={"text": session_reply.text},
    )
    session.add(delivery)
    session.flush()
    try:
        await send_text(chat_id, session_reply.text)
    except Exception as exc:
        delivery.status = "failed"
        _record_delivery_event(session, delivery, "nightly_learning_delivery_failed", str(exc))
        session.commit()
        raise

    delivery.status = "sent"
    delivery.sent_at = utc_now()
    _record_delivery_event(session, delivery, "nightly_learning_delivery_sent")
    session.commit()
    return delivery


def _select_eligible_content(session: Session, user_id: str) -> Content | None:
    formally_delivered = select(Delivery.content_id).where(
        Delivery.user_id == user_id,
        Delivery.delivery_type == "nightly_learning",
        Delivery.status == "sent",
    )
    return session.scalar(
        select(Content)
        .join(LearningQuestion, LearningQuestion.content_id == Content.id)
        .where(
            Content.user_id == user_id,
            Content.queue_type == "deep_learning",
            LearningQuestion.verification_status == "verified",
            Content.id.not_in(formally_delivered),
        )
        .group_by(Content.id)
        .having(func.count(LearningQuestion.id) >= 3)
        .order_by(Content.id.desc())
        .limit(1)
    )


def _record_delivery_event(
    session: Session, delivery: Delivery, event_type: str, error: str = ""
) -> None:
    metadata = {
        "delivery_id": delivery.id,
        "content_id": delivery.content_id,
        "learning_session_id": delivery.learning_session_id,
        "delivery_type": delivery.delivery_type,
    }
    record_trace(
        session,
        stage="real_world_action",
        event_type=event_type,
        output_summary=error,
        metadata=metadata,
    )
    record_audit(
        session,
        action=event_type,
        entity_type="delivery",
        entity_id=str(delivery.id),
        reason=error,
        metadata=metadata,
    )
