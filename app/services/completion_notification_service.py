from collections.abc import Awaitable, Callable

from sqlalchemy.orm import Session

from app.models.content import Content
from app.services.preference_service import get_or_create_preferences
from app.services.telemetry import record_audit, record_trace

TextSender = Callable[[str, str], Awaitable[None]]
COMPLETION_SUMMARY_LIMIT = 120


async def notify_processing_completed(
    session: Session,
    *,
    user_id: str,
    chat_id: str,
    content_id: int | None,
    send_text: TextSender,
) -> bool:
    preference = get_or_create_preferences(session, user_id)
    if preference.reply_mode != "active" or content_id is None:
        session.commit()
        return False

    content = session.get(Content, content_id)
    if content is None:
        session.commit()
        return False

    text = _format_completion(content)
    await send_text(chat_id, text)
    metadata = {
        "content_id": content.id,
        "user_id": user_id,
        "queue_type": content.queue_type,
    }
    record_trace(
        session,
        stage="real_world_action",
        event_type="processing_completion_sent",
        output_summary=text,
        metadata=metadata,
    )
    record_audit(
        session,
        actor="system",
        action="processing_completion_sent",
        entity_type="content",
        entity_id=str(content.id),
        reason="Active-mode processing completion notification sent.",
        metadata=metadata,
    )
    session.commit()
    return True


def _format_completion(content: Content) -> str:
    if content.confidence_level in {"C", "D"} or not content.source_text.strip():
        return "已整理完成。暂时没有读取到可用正文，我会先保存链接。"
    parts = [f"已整理完成，进入{_queue_label(content.queue_type)}。"]
    if content.summary.strip():
        parts.append(f"摘要：{_compact_summary(content.summary)}")
    return "\n".join(parts)


def _compact_summary(summary: str) -> str:
    compact = " ".join(summary.split())
    if len(compact) <= COMPLETION_SUMMARY_LIMIT:
        return compact
    return f"{compact[:COMPLETION_SUMMARY_LIMIT]}..."


def _queue_label(queue_type: str) -> str:
    return {
        "quick_awareness": "快速知晓队列",
        "deep_learning": "深度学习队列",
        "deep_learning_candidate": "深度学习候选队列",
        "pending_completion": "待补充队列",
        "low_value_archive": "低价值归档",
    }.get(queue_type, "待处理队列")
