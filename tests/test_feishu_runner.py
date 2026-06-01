import asyncio

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.channels.base import IncomingMessage
from app.models.audit import AuditEvent
from app.models.base import Base
from app.models.trace import TraceEvent
import app.channels.feishu_runner as runner


class FailingPipeline:
    async def process_text(self, session, *, user_id: str, text: str) -> None:
        raise RuntimeError("Background exploded")


def test_background_processing_failure_is_traced(monkeypatch) -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(runner, "SessionLocal", session_local)
    monkeypatch.setattr(runner, "content_pipeline", FailingPipeline())
    message = IncomingMessage(
        channel="feishu",
        external_message_id="om_123",
        chat_id="oc_123",
        sender_id="ou_123",
        message_type="text",
        text="https://mp.weixin.qq.com/s/abc",
    )

    asyncio.run(runner._process_link_in_background(message))

    with session_local() as session:
        trace = session.scalar(
            select(TraceEvent).where(
                TraceEvent.event_type == "background_processing_failed"
            )
        )
        audit = session.scalar(
            select(AuditEvent).where(
                AuditEvent.action == "background_processing_failed"
            )
        )
        assert trace is not None
        assert "Background exploded" in trace.output_summary
        assert audit is not None
