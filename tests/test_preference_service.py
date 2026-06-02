from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.models.audit import AuditEvent
from app.models.base import Base
from app.models.preference import UserPreference
from app.models.trace import TraceEvent
from app.services.preference_service import (
    get_or_create_preferences,
    handle_preference_command,
)


def _session_local() -> sessionmaker:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)


def test_default_preferences_are_created_once() -> None:
    session_local = _session_local()
    with session_local() as session:
        preference = get_or_create_preferences(session, "ou_123")
        session.commit()
        same_preference = get_or_create_preferences(session, "ou_123")

        assert same_preference.id == preference.id
        assert preference.reply_mode == "quiet"
        assert preference.quick_digest_time == "08:30"
        assert preference.nightly_learning_time == "20:30"
        assert preference.timezone == "Asia/Shanghai"
        assert preference.instant_news_enabled is False
        assert len(session.scalars(select(UserPreference)).all()) == 1


def test_direct_commands_persist_preferences_and_audit_changes() -> None:
    session_local = _session_local()
    with session_local() as session:
        assert handle_preference_command(
            session, user_id="ou_123", text="切换到积极模式"
        ).text == "已切换到积极模式。"
        handle_preference_command(session, user_id="ou_123", text="开启即时新闻提醒")
        handle_preference_command(
            session, user_id="ou_123", text="设置早间简报时间 09:15"
        )
        reply = handle_preference_command(session, user_id="ou_123", text="查看设置")

        preference = session.scalar(select(UserPreference))
        assert preference is not None
        assert preference.reply_mode == "active"
        assert preference.instant_news_enabled is True
        assert preference.quick_digest_time == "09:15"
        assert "回复模式：积极模式" in reply.text
        assert "即时新闻提醒：开启" in reply.text
        assert "早间简报：09:15" in reply.text
        assert session.scalar(
            select(AuditEvent).where(AuditEvent.action == "reply_mode_changed")
        )
        assert session.scalar(
            select(TraceEvent).where(
                TraceEvent.event_type == "instant_news_preference_changed"
            )
        )


def test_guided_edit_survives_service_reconstruction_and_can_cancel() -> None:
    session_local = _session_local()
    with session_local() as session:
        reply = handle_preference_command(
            session, user_id="ou_123", text="修改推送时间"
        )
        assert "你想修改哪项" in reply.text

    with session_local() as session:
        reply = handle_preference_command(session, user_id="ou_123", text="晚间学习")
        assert "请输入新的晚间学习时间" in reply.text
        invalid = handle_preference_command(session, user_id="ou_123", text="25:90")
        assert "时间格式不正确" in invalid.text
        updated = handle_preference_command(session, user_id="ou_123", text="21:45")
        assert updated.text == "已将晚间学习时间设置为 21:45。"
        preference = session.scalar(select(UserPreference))
        assert preference is not None
        assert preference.nightly_learning_time == "21:45"
        assert preference.guided_edit_step == ""

        handle_preference_command(session, user_id="ou_123", text="修改推送时间")
        cancelled = handle_preference_command(session, user_id="ou_123", text="取消修改")
        assert cancelled.text == "已取消修改。"
        assert preference.guided_edit_step == ""
