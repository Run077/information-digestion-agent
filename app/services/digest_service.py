from collections.abc import Awaitable, Callable
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.base import utc_now
from app.models.content import Content
from app.models.delivery import Delivery
from app.channels.feishu_cards import build_quick_awareness_digest_card
from app.services.telemetry import record_audit, record_trace

TextSender = Callable[[str, str], Awaitable[None]]
CardSender = Callable[[str, dict], Awaitable[None]]
SHANGHAI = ZoneInfo("Asia/Shanghai")


async def deliver_quick_awareness_digest(
    session: Session,
    *,
    user_id: str,
    chat_id: str,
    delivery_date: date,
    send_text: TextSender,
    send_card: CardSender | None = None,
    is_test: bool = False,
    content_date: date | None = None,
) -> Delivery | None:
    delivery_type = "quick_awareness_digest_test" if is_test else "quick_awareness_digest"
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

    target_date = content_date or delivery_date - timedelta(days=1)
    items = _select_digest_items(session, user_id=user_id, content_date=target_date)
    if not items:
        return None

    text = _format_digest(items)
    delivery = Delivery(
        user_id=user_id,
        content_id=None,
        learning_session_id=None,
        delivery_type=delivery_type,
        delivery_date=delivery_date,
        chat_id=chat_id,
        status="pending",
        payload_json={"text": text, "content_ids": [item.id for item in items]},
    )
    session.add(delivery)
    session.flush()
    try:
        if send_card:
            try:
                await send_card(chat_id, build_quick_awareness_digest_card(items))
                _record_event(session, delivery, "quick_awareness_digest_card_sent")
            except Exception as exc:
                _record_event(
                    session,
                    delivery,
                    "quick_awareness_digest_card_fallback",
                    str(exc),
                )
                await send_text(chat_id, text)
        else:
            await send_text(chat_id, text)
    except Exception as exc:
        delivery.status = "failed"
        _record_event(session, delivery, "quick_awareness_digest_failed", str(exc))
        session.commit()
        raise

    delivery.status = "sent"
    delivery.sent_at = utc_now()
    _record_event(session, delivery, "quick_awareness_digest_sent")
    session.commit()
    return delivery


def _select_digest_items(
    session: Session, *, user_id: str, content_date: date
) -> list[Content]:
    start = datetime.combine(content_date, time.min, tzinfo=SHANGHAI).astimezone(
        ZoneInfo("UTC")
    )
    end = start + timedelta(days=1)
    return session.scalars(
        select(Content)
        .where(
            Content.user_id == user_id,
            Content.queue_type == "quick_awareness",
            Content.confidence_level.in_(("A", "B")),
            Content.created_at >= start,
            Content.created_at < end,
        )
        .order_by(
            Content.timeliness_score.desc(),
            Content.value_score.desc(),
            Content.id.desc(),
        )
        .limit(3)
    ).all()


def _format_digest(items: list[Content]) -> str:
    parts = [f"早上好，昨天有 {len(items)} 条值得快速了解的信息。"]
    for position, item in enumerate(items, start=1):
        parts.extend(
            [
                "",
                "──────────",
                f"{position}. {item.title or '未命名内容'}",
                f"摘要：{item.summary or '暂无摘要'}",
                (
                    "为什么值得关注："
                    f"时效性 {item.timeliness_score}，价值 {item.value_score}"
                ),
            ]
        )
    return "\n".join(parts)


def _record_event(
    session: Session, delivery: Delivery, event_type: str, error: str = ""
) -> None:
    metadata = {
        "delivery_id": delivery.id,
        "delivery_type": delivery.delivery_type,
        "content_ids": delivery.payload_json.get("content_ids", []),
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
