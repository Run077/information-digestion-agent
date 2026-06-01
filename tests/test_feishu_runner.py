from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.channels.base import IncomingMessage
from app.models.audit import AuditEvent
from app.models.base import Base
from app.models.job import Job
from app.models.trace import TraceEvent
import app.channels.feishu_runner as runner


class FakeFeishuChannel:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []

    async def send_text(self, chat_id: str, reply: str) -> None:
        self.sent.append((chat_id, reply))


def test_link_submission_is_acknowledged_and_enqueued(monkeypatch) -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(runner, "SessionLocal", session_local)
    channel = FakeFeishuChannel()
    monkeypatch.setattr(runner, "feishu_channel", channel, raising=False)
    message = IncomingMessage(
        channel="feishu",
        external_message_id="om_123",
        chat_id="oc_123",
        sender_id="ou_123",
        message_type="text",
        text="https://mp.weixin.qq.com/s/abc",
    )

    import asyncio

    asyncio.run(runner.handle_feishu_message(message))

    with session_local() as session:
        job = session.scalar(select(Job))
        trace = session.scalar(
            select(TraceEvent).where(
                TraceEvent.event_type == "link_processing_enqueued"
            )
        )
        audit = session.scalar(
            select(AuditEvent).where(
                AuditEvent.action == "link_processing_enqueued"
            )
        )
        assert channel.sent == [("oc_123", "已收下，正在整理。")]
        assert job is not None
        assert job.job_type == "process_link"
        assert job.payload["user_id"] == "ou_123"
        assert trace is not None
        assert audit is not None
