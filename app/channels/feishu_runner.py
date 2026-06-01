import logging

from app.brain.factory import build_classifier, build_question_generator
from app.channels.base import IncomingMessage
from app.channels.feishu import FeishuChannelAdapter
from app.models.base import SessionLocal, create_all_tables
from app.orchestration.content_pipeline import ContentPipeline
from app.services.command_service import reply_for_text
from app.services.message_service import save_incoming_message
from app.services.learning_service import preview_latest_learning_questions
from app.services.learning_service import LearningQuestionService
from app.services.telemetry import record_audit, record_trace
from app.settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()
feishu_channel: FeishuChannelAdapter
content_pipeline = ContentPipeline(
    classifier=build_classifier(settings),
    learning_service=LearningQuestionService(build_question_generator(settings)),
)


async def handle_feishu_message(message: IncomingMessage) -> None:
    with SessionLocal() as session:
        is_new = save_incoming_message(session, message)
    if not is_new:
        logger.info("Ignoring duplicate Feishu message %s", message.external_message_id)
        return

    if message.text.strip() == "查看学习题":
        with SessionLocal() as session:
            reply = preview_latest_learning_questions(session, message.sender_id)
    else:
        with SessionLocal() as session:
            outcome = await content_pipeline.process_text(
                session, user_id=message.sender_id, text=message.text
            )
        reply = outcome.reply if outcome.handled else reply_for_text(message.text)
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
