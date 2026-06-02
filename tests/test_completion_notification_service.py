import asyncio

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.models.base import Base
from app.models.content import Content
from app.models.preference import UserPreference
from app.models.trace import TraceEvent
from app.services.completion_notification_service import notify_processing_completed


def _session_local() -> sessionmaker:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)


def _content(*, confidence: str = "A", summary: str = "一行摘要") -> Content:
    return Content(
        user_id="ou_123",
        original_url="https://mp.weixin.qq.com/s/abc",
        normalized_url="https://mp.weixin.qq.com/s/abc",
        source_platform="wechat_article",
        source_type="direct",
        title="AI 新闻",
        source_text="正文",
        confidence_level=confidence,
        confidence_reason="public article",
        queue_type="quick_awareness",
        summary=summary,
    )


def test_quiet_mode_does_not_send_completion_notification() -> None:
    session_local = _session_local()
    sent: list[tuple[str, str]] = []

    async def send_text(chat_id: str, text: str) -> None:
        sent.append((chat_id, text))

    with session_local() as session:
        content = _content()
        session.add(content)
        session.commit()

        delivered = asyncio.run(
            notify_processing_completed(
                session,
                user_id="ou_123",
                chat_id="oc_123",
                content_id=content.id,
                send_text=send_text,
            )
        )

        assert delivered is False
        assert sent == []


def test_active_mode_sends_grounded_summary_and_trace() -> None:
    session_local = _session_local()
    sent: list[tuple[str, str]] = []

    async def send_text(chat_id: str, text: str) -> None:
        sent.append((chat_id, text))

    with session_local() as session:
        content = _content()
        session.add_all([content, UserPreference(user_id="ou_123", reply_mode="active")])
        session.commit()

        delivered = asyncio.run(
            notify_processing_completed(
                session,
                user_id="ou_123",
                chat_id="oc_123",
                content_id=content.id,
                send_text=send_text,
            )
        )

        assert delivered is True
        assert sent == [
            ("oc_123", "已整理完成，进入快速知晓队列。\n摘要：一行摘要")
        ]
        assert session.scalar(
            select(TraceEvent).where(
                TraceEvent.event_type == "processing_completion_sent"
            )
        )


def test_active_mode_does_not_summarize_unreadable_content() -> None:
    session_local = _session_local()
    sent: list[tuple[str, str]] = []

    async def send_text(chat_id: str, text: str) -> None:
        sent.append((chat_id, text))

    with session_local() as session:
        content = _content(confidence="D", summary="")
        content.source_text = ""
        session.add_all([content, UserPreference(user_id="ou_123", reply_mode="active")])
        session.commit()

        asyncio.run(
            notify_processing_completed(
                session,
                user_id="ou_123",
                chat_id="oc_123",
                content_id=content.id,
                send_text=send_text,
            )
        )

        assert sent == [
            ("oc_123", "已整理完成。暂时没有读取到可用正文，我会先保存链接。")
        ]


def test_active_mode_compacts_long_summary() -> None:
    session_local = _session_local()
    sent: list[tuple[str, str]] = []

    async def send_text(chat_id: str, text: str) -> None:
        sent.append((chat_id, text))

    with session_local() as session:
        content = _content(summary="新闻  更新  " + "内容" * 80)
        session.add_all([content, UserPreference(user_id="ou_123", reply_mode="active")])
        session.commit()

        asyncio.run(
            notify_processing_completed(
                session,
                user_id="ou_123",
                chat_id="oc_123",
                content_id=content.id,
                send_text=send_text,
            )
        )

        summary = sent[0][1].split("摘要：", maxsplit=1)[1]
        assert "\n" not in summary
        assert "  " not in summary
        assert summary.endswith("...")
        assert len(summary) == 123
