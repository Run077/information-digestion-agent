from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.channels.base import IncomingMessage
from app.models.audit import AuditEvent
from app.models.base import Base
from app.models.message import ChannelMessage
from app.models.trace import TraceEvent
from app.services.message_service import save_incoming_message


def test_incoming_message_is_idempotent() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine, expire_on_commit=False)
    message = IncomingMessage(
        channel="feishu",
        external_message_id="om_123",
        chat_id="oc_123",
        sender_id="ou_123",
        message_type="text",
        text="https://example.com/article",
    )

    with session_local() as session:
        assert save_incoming_message(session, message) is True
        assert save_incoming_message(session, message) is False

        assert len(session.scalars(select(ChannelMessage)).all()) == 1
        assert len(session.scalars(select(TraceEvent)).all()) == 1
        assert len(session.scalars(select(AuditEvent)).all()) == 1
