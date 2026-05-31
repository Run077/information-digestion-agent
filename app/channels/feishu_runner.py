import logging

from app.channels.base import IncomingMessage
from app.channels.feishu import FeishuChannelAdapter
from app.models.base import SessionLocal, create_all_tables
from app.services.command_service import reply_for_text
from app.services.message_service import save_incoming_message
from app.services.telemetry import record_audit, record_trace
from app.settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()
feishu_channel: FeishuChannelAdapter


async def handle_feishu_message(message: IncomingMessage) -> None:
    with SessionLocal() as session:
        is_new = save_incoming_message(session, message)
    if not is_new:
        logger.info("Ignoring duplicate Feishu message %s", message.external_message_id)
        return

    reply = reply_for_text(message.text)
    await feishu_channel.send_text(message.chat_id, reply)
    with SessionLocal() as session:
        record_trace(
            session,
            stage="real_world_action",
            event_type="confirmation_sent",
            output_summary=reply,
            metadata={"chat_id": message.chat_id},
        )
        record_audit(
            session,
            action="confirmation_sent",
            entity_type="chat",
            entity_id=message.chat_id,
            reason="Acknowledge an accepted inbound message",
        )
        session.commit()


def main() -> None:
    global feishu_channel

    if not settings.feishu_enabled:
        raise ValueError("Set FEISHU_ENABLED=true before starting the Feishu channel")
    create_all_tables()
    feishu_channel = FeishuChannelAdapter(settings, handle_feishu_message)
    feishu_channel.run_forever()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
