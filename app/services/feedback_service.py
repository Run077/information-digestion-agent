import re
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.base import utc_now
from app.models.delivery import Delivery
from app.models.feedback import FeedbackEvent
from app.services.telemetry import record_audit, record_trace

FEEDBACK_ACTIONS = {
    "有用": ("useful", "有用"),
    "没用": ("not_useful", "没用"),
    "跳过": ("skipped", "跳过"),
    "不感兴趣": ("not_interested", "不感兴趣"),
    "分类不对": ("wrong_category", "分类不对"),
}
CORRECT_QUEUE_OPTIONS = {
    "1": ("quick_awareness", "快速知晓"),
    "2": ("deep_learning", "深度学习"),
    "3": ("experience", "待体验"),
    "4": ("cognitive_reflection", "认知沉淀"),
    "5": ("low_value_archive", "低价值归档"),
}
ELIGIBLE_DELIVERY_TYPES = {
    "quick_awareness_digest",
    "quick_awareness_digest_test",
    "nightly_learning",
    "nightly_learning_test",
}
FEEDBACK_PATTERN = re.compile(r"^(有用|没用|跳过|不感兴趣|分类不对)(?:\s+(\d+))?$")


@dataclass(frozen=True)
class FeedbackReply:
    handled: bool
    text: str = ""


def handle_feedback_message(
    session: Session, *, user_id: str, text: str
) -> FeedbackReply:
    normalized = text.strip()
    pending = _pending_correction(session, user_id)
    if pending and normalized in CORRECT_QUEUE_OPTIONS:
        queue_type, queue_label = CORRECT_QUEUE_OPTIONS[normalized]
        pending.correct_queue_type = queue_type
        pending.status = "completed"
        _record_event(session, pending, "category_correction_completed")
        session.commit()
        return FeedbackReply(
            True,
            f"已记录：第 {pending.position} 条，分类应为{queue_label}。",
        )

    match = FEEDBACK_PATTERN.fullmatch(normalized)
    if not match:
        if pending and normalized.isdigit():
            _record_event(session, pending, "category_correction_invalid_answer")
            session.commit()
            return FeedbackReply(True, _category_question(pending.position))
        session.commit()
        return FeedbackReply(False)

    action_text, position_text = match.groups()
    feedback_type, feedback_label = FEEDBACK_ACTIONS[action_text]
    requested_position = int(position_text) if position_text else None
    target = _resolve_feedback_target(
        session, user_id=user_id, requested_position=requested_position
    )
    if target.error:
        _record_attribution_failure(session, user_id, feedback_type, target.error)
        session.commit()
        return FeedbackReply(True, target.error)

    event = FeedbackEvent(
        user_id=user_id,
        content_id=target.content_id,
        delivery_id=target.delivery_id,
        delivery_type=target.delivery_type,
        feedback_type=feedback_type,
        position=target.position,
        status="pending_correction" if feedback_type == "wrong_category" else "recorded",
        raw_text=normalized,
    )
    session.add(event)
    session.flush()
    _record_event(
        session,
        event,
        "category_correction_requested"
        if feedback_type == "wrong_category"
        else "feedback_recorded",
    )
    session.commit()

    if feedback_type == "wrong_category":
        return FeedbackReply(True, _category_question(event.position))
    return FeedbackReply(True, f"已记录：第 {event.position} 条，{feedback_label}。")


@dataclass(frozen=True)
class FeedbackTarget:
    content_id: int = 0
    delivery_id: int = 0
    delivery_type: str = ""
    position: int = 1
    error: str = ""


def _resolve_feedback_target(
    session: Session, *, user_id: str, requested_position: int | None
) -> FeedbackTarget:
    delivery = _latest_eligible_delivery(session, user_id)
    if not delivery:
        return FeedbackTarget(error="最近没有可反馈的推送内容。")
    content_ids = _content_ids_for_delivery(delivery)
    if not content_ids:
        return FeedbackTarget(error="没有找到可反馈内容。")
    position = requested_position or 1
    if position < 1 or position > len(content_ids):
        return FeedbackTarget(error=f"没有找到第 {position} 条可反馈内容。")
    return FeedbackTarget(
        content_id=content_ids[position - 1],
        delivery_id=delivery.id,
        delivery_type=delivery.delivery_type,
        position=position,
    )


def _latest_eligible_delivery(session: Session, user_id: str) -> Delivery | None:
    threshold = utc_now() - timedelta(days=7)
    return session.scalar(
        select(Delivery)
        .where(
            Delivery.user_id == user_id,
            Delivery.status == "sent",
            Delivery.delivery_type.in_(ELIGIBLE_DELIVERY_TYPES),
            Delivery.sent_at.is_not(None),
            Delivery.sent_at >= threshold,
        )
        .order_by(Delivery.sent_at.desc(), Delivery.id.desc())
        .limit(1)
    )


def _content_ids_for_delivery(delivery: Delivery) -> list[int]:
    if delivery.delivery_type.startswith("quick_awareness_digest"):
        return [int(item) for item in delivery.payload_json.get("content_ids", [])]
    return [delivery.content_id] if delivery.content_id else []


def _pending_correction(session: Session, user_id: str) -> FeedbackEvent | None:
    return session.scalar(
        select(FeedbackEvent)
        .where(
            FeedbackEvent.user_id == user_id,
            FeedbackEvent.feedback_type == "wrong_category",
            FeedbackEvent.status == "pending_correction",
        )
        .order_by(FeedbackEvent.id.desc())
        .limit(1)
    )


def _category_question(position: int) -> str:
    return "\n".join(
        [
            f"你觉得第 {position} 条更应该归到哪一类？",
            "",
            "1. 快速知晓",
            "2. 深度学习",
            "3. 待体验",
            "4. 认知沉淀",
            "5. 低价值归档",
        ]
    )


def _record_event(session: Session, event: FeedbackEvent, event_type: str) -> None:
    metadata = {
        "feedback_event_id": event.id,
        "user_id": event.user_id,
        "delivery_id": event.delivery_id,
        "delivery_type": event.delivery_type,
        "content_id": event.content_id,
        "position": event.position,
        "feedback_type": event.feedback_type,
        "correct_queue_type": event.correct_queue_type,
        "status": event.status,
    }
    record_trace(session, stage="feedback", event_type=event_type, metadata=metadata)
    record_audit(
        session,
        actor=event.user_id,
        action=event_type,
        entity_type="feedback_event",
        entity_id=str(event.id),
        metadata=metadata,
    )


def _record_attribution_failure(
    session: Session, user_id: str, feedback_type: str, error: str
) -> None:
    metadata = {"user_id": user_id, "feedback_type": feedback_type}
    record_trace(
        session,
        stage="feedback",
        event_type="feedback_attribution_failed",
        output_summary=error,
        metadata=metadata,
    )
    record_audit(
        session,
        actor=user_id,
        action="feedback_attribution_failed",
        reason=error,
        metadata=metadata,
    )
