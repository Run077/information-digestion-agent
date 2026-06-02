import re
from dataclasses import dataclass
from datetime import time

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.preference import UserPreference
from app.services.telemetry import record_audit, record_trace

TIME_PATTERN = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")
QUICK_TIME_PREFIX = "设置早间简报时间 "
NIGHTLY_TIME_PREFIX = "设置晚间学习时间 "


@dataclass(frozen=True)
class PreferenceCommandReply:
    handled: bool
    text: str = ""


def get_or_create_preferences(session: Session, user_id: str) -> UserPreference:
    preference = session.scalar(
        select(UserPreference).where(UserPreference.user_id == user_id)
    )
    if preference:
        return preference
    preference = UserPreference(user_id=user_id)
    session.add(preference)
    session.flush()
    _record_change(session, preference, "preference_defaults_created")
    return preference


def handle_preference_command(
    session: Session, *, user_id: str, text: str
) -> PreferenceCommandReply:
    normalized = text.strip()
    preference = get_or_create_preferences(session, user_id)

    if normalized == "查看设置":
        session.commit()
        return PreferenceCommandReply(True, format_preferences(preference))
    if normalized == "切换到安静模式":
        preference.reply_mode = "quiet"
        return _save(session, preference, "reply_mode_changed", "已切换到安静模式。")
    if normalized == "切换到积极模式":
        preference.reply_mode = "active"
        return _save(session, preference, "reply_mode_changed", "已切换到积极模式。")
    if normalized == "开启即时新闻提醒":
        preference.instant_news_enabled = True
        return _save(
            session,
            preference,
            "instant_news_preference_changed",
            "已开启即时新闻提醒偏好。V0.1 暂不自动即时推送，我会先积累样本。",
        )
    if normalized == "关闭即时新闻提醒":
        preference.instant_news_enabled = False
        return _save(
            session,
            preference,
            "instant_news_preference_changed",
            "已关闭即时新闻提醒。",
        )
    if normalized.startswith(QUICK_TIME_PREFIX):
        return _set_time(
            session,
            preference,
            field="quick_digest_time",
            value=normalized.removeprefix(QUICK_TIME_PREFIX).strip(),
            label="早间简报",
        )
    if normalized.startswith(NIGHTLY_TIME_PREFIX):
        return _set_time(
            session,
            preference,
            field="nightly_learning_time",
            value=normalized.removeprefix(NIGHTLY_TIME_PREFIX).strip(),
            label="晚间学习",
        )
    if normalized == "修改推送时间":
        preference.guided_edit_step = "choose_delivery"
        return _save(session, preference, "guided_edit_started", _choose_delivery_reply())
    if normalized == "取消修改" and preference.guided_edit_step:
        preference.guided_edit_step = ""
        return _save(session, preference, "guided_edit_cancelled", "已取消修改。")

    if preference.guided_edit_step == "choose_delivery":
        if normalized == "早间简报":
            preference.guided_edit_step = "quick_digest_time"
            return _save(
                session,
                preference,
                "guided_edit_step_changed",
                "请输入新的早间简报时间，例如：08:30。\n发送“取消修改”可退出。",
            )
        if normalized == "晚间学习":
            preference.guided_edit_step = "nightly_learning_time"
            return _save(
                session,
                preference,
                "guided_edit_step_changed",
                "请输入新的晚间学习时间，例如：20:30。\n发送“取消修改”可退出。",
            )
        session.commit()
        return PreferenceCommandReply(True, _choose_delivery_reply())
    if preference.guided_edit_step == "quick_digest_time":
        return _set_time(
            session,
            preference,
            field="quick_digest_time",
            value=normalized,
            label="早间简报",
            guided=True,
        )
    if preference.guided_edit_step == "nightly_learning_time":
        return _set_time(
            session,
            preference,
            field="nightly_learning_time",
            value=normalized,
            label="晚间学习",
            guided=True,
        )

    session.commit()
    return PreferenceCommandReply(False)


def parse_preference_time(value: str) -> time:
    if not TIME_PATTERN.fullmatch(value):
        raise ValueError("Time must use HH:MM format.")
    hour, minute = value.split(":")
    return time(hour=int(hour), minute=int(minute))


def format_preferences(preference: UserPreference) -> str:
    mode = "安静模式" if preference.reply_mode == "quiet" else "积极模式"
    instant = "开启" if preference.instant_news_enabled else "关闭"
    return "\n".join(
        [
            "当前设置",
            f"- 回复模式：{mode}",
            f"- 早间简报：{preference.quick_digest_time}",
            f"- 晚间学习：{preference.nightly_learning_time}",
            f"- 即时新闻提醒：{instant}",
            "- 时区：北京时间",
        ]
    )


def _set_time(
    session: Session,
    preference: UserPreference,
    *,
    field: str,
    value: str,
    label: str,
    guided: bool = False,
) -> PreferenceCommandReply:
    try:
        parse_preference_time(value)
    except ValueError:
        session.commit()
        return PreferenceCommandReply(
            True, "时间格式不正确。请输入 24 小时制时间，例如：08:30。"
        )
    setattr(preference, field, value)
    if guided:
        preference.guided_edit_step = ""
    return _save(
        session,
        preference,
        "delivery_time_changed",
        f"已将{label}时间设置为 {value}。",
    )


def _save(
    session: Session,
    preference: UserPreference,
    event_type: str,
    reply: str,
) -> PreferenceCommandReply:
    _record_change(session, preference, event_type)
    session.commit()
    return PreferenceCommandReply(True, reply)


def _record_change(
    session: Session, preference: UserPreference, event_type: str
) -> None:
    metadata = {
        "user_id": preference.user_id,
        "reply_mode": preference.reply_mode,
        "quick_digest_time": preference.quick_digest_time,
        "nightly_learning_time": preference.nightly_learning_time,
        "timezone": preference.timezone,
        "instant_news_enabled": preference.instant_news_enabled,
        "guided_edit_step": preference.guided_edit_step,
    }
    record_trace(
        session,
        stage="context",
        event_type=event_type,
        metadata=metadata,
    )
    record_audit(
        session,
        actor=preference.user_id,
        action=event_type,
        entity_type="user_preference",
        entity_id=str(preference.id),
        metadata=metadata,
    )


def _choose_delivery_reply() -> str:
    return "\n".join(
        [
            "你想修改哪项？",
            "- 早间简报",
            "- 晚间学习",
            "",
            "发送“取消修改”可退出。",
        ]
    )
