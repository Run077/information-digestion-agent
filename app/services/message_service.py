from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.channels.base import IncomingMessage
from app.models.message import ChannelMessage
from app.services.telemetry import record_audit, record_trace


def save_incoming_message(session: Session, message: IncomingMessage) -> bool:
    record = ChannelMessage(
        channel=message.channel,
        external_message_id=message.external_message_id,
        chat_id=message.chat_id,
        sender_id=message.sender_id,
        message_type=message.message_type,
        text=message.text,
        raw_payload=message.raw_payload,
    )
    session.add(record)
    try:
        session.flush()
    except IntegrityError:
        session.rollback()
        return False

    record_trace(
        session,
        stage="channel_adapter",
        event_type="message_received",
        input_summary=message.text[:500],
        metadata={
            "channel": message.channel,
            "external_message_id": message.external_message_id,
            "chat_id": message.chat_id,
        },
    )
    record_audit(
        session,
        actor=message.sender_id,
        action="channel_message_received",
        entity_type="channel_message",
        entity_id=message.external_message_id,
        reason="Inbound user message normalized and stored",
    )
    session.commit()
    return True
