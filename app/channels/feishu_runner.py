import logging
from datetime import date

from app.channels.base import IncomingMessage
from app.channels.feishu import FeishuChannelAdapter
from app.models.base import SessionLocal, create_all_tables
from app.jobs.repository import enqueue
from app.services.delivery_service import deliver_nightly_learning
from app.services.digest_service import deliver_quick_awareness_digest
from app.services.command_service import reply_for_text
from app.services.feedback_service import handle_feedback_message
from app.services.message_service import save_incoming_message
from app.services.onboarding_service import (
    handle_onboarding_message,
    invite_on_first_link,
)
from app.services.preference_service import handle_preference_command
from app.services.learning_service import preview_latest_learning_questions
from app.services.learning_session_service import (
    advance_session,
    end_session,
    reveal_current_answer,
    skip_session,
    start_or_resume_session,
)
from app.parsers.url_tools import extract_first_url
from app.services.telemetry import record_audit, record_trace
from app.settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()
feishu_channel: FeishuChannelAdapter
LEARNING_COMMANDS = {
    "开始学习": start_or_resume_session,
    "查看答案": reveal_current_answer,
    "下一题": advance_session,
    "结束学习": end_session,
    "今晚跳过": skip_session,
}
ONBOARDING_COMMANDS = {"开始引导", "完善偏好", "跳过引导"}


async def handle_feishu_message(message: IncomingMessage) -> None:
    with SessionLocal() as session:
        is_new = save_incoming_message(session, message)
    if not is_new:
        logger.info("Ignoring duplicate Feishu message %s", message.external_message_id)
        return

    if message.text.strip() == "查看学习题":
        with SessionLocal() as session:
            reply = preview_latest_learning_questions(session, message.sender_id)
        await _send_reply(message.chat_id, reply)
        return

    if message.text.strip() == "测试晚间推送":
        with SessionLocal() as session:
            delivery = await deliver_nightly_learning(
                session,
                user_id=message.sender_id,
                chat_id=message.chat_id,
                delivery_date=date.today(),
                send_text=feishu_channel.send_text,
                is_test=True,
            )
        if not delivery:
            await _send_reply(message.chat_id, "目前没有可推送的深度学习内容。")
        return

    if message.text.strip() == "测试快速知晓简报":
        with SessionLocal() as session:
            delivery = await deliver_quick_awareness_digest(
                session,
                user_id=message.sender_id,
                chat_id=message.chat_id,
                delivery_date=date.today(),
                content_date=date.today(),
                send_text=feishu_channel.send_text,
                is_test=True,
            )
        if not delivery:
            await _send_reply(message.chat_id, "今天还没有可测试的快速知晓内容。")
        return

    learning_command = LEARNING_COMMANDS.get(message.text.strip())
    if learning_command:
        with SessionLocal() as session:
            reply = learning_command(session, message.sender_id).text
        await _send_reply(message.chat_id, reply)
        return

    if message.text.strip() == "帮助":
        await _send_reply(message.chat_id, reply_for_text(message.text))
        return

    if message.text.strip() in ONBOARDING_COMMANDS:
        with SessionLocal() as session:
            onboarding_reply = handle_onboarding_message(
                session, user_id=message.sender_id, text=message.text
            )
        await _send_reply(message.chat_id, onboarding_reply.text)
        return

    with SessionLocal() as session:
        preference_reply = handle_preference_command(
            session, user_id=message.sender_id, text=message.text
        )
    if preference_reply.handled:
        await _send_reply(message.chat_id, preference_reply.text)
        return

    if extract_first_url(message.text):
        await _send_reply(message.chat_id, "已收下，正在整理。")
        with SessionLocal() as session:
            job = enqueue(
                session,
                job_type="process_link",
                payload={
                    "user_id": message.sender_id,
                    "chat_id": message.chat_id,
                    "text": message.text,
                },
            )
            session.flush()
            record_trace(
                session,
                stage="lifecycle",
                event_type="link_processing_enqueued",
                input_summary=message.text[:500],
                metadata={"job_id": job.id, "chat_id": message.chat_id},
            )
            record_audit(
                session,
                actor=message.sender_id,
                action="link_processing_enqueued",
                entity_type="job",
                entity_id=str(job.id),
                reason="Accepted link queued for durable background processing.",
            )
            session.commit()
        with SessionLocal() as session:
            invitation = invite_on_first_link(session, message.sender_id)
        if invitation:
            await _send_reply(message.chat_id, invitation)
        return

    with SessionLocal() as session:
        feedback_reply = handle_feedback_message(
            session, user_id=message.sender_id, text=message.text
        )
    if feedback_reply.handled:
        await _send_reply(message.chat_id, feedback_reply.text)
        return

    with SessionLocal() as session:
        onboarding_reply = handle_onboarding_message(
            session, user_id=message.sender_id, text=message.text
        )
    if onboarding_reply.handled:
        await _send_reply(message.chat_id, onboarding_reply.text)
        return

    reply = reply_for_text(message.text)
    await _send_reply(message.chat_id, reply)


async def _send_reply(chat_id: str, reply: str) -> None:
    await feishu_channel.send_text(chat_id, reply)
    with SessionLocal() as session:
        record_trace(
            session,
            stage="real_world_action",
            event_type="confirmation_sent",
            output_summary=reply,
            metadata={"chat_id": chat_id},
        )
        record_audit(
            session,
            action="confirmation_sent",
            entity_type="chat",
            entity_id=chat_id,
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
