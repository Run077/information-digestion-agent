import re
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.profile import UserProfile
from app.services.preference_service import get_or_create_preferences
from app.services.telemetry import record_audit, record_trace

TOPIC_OPTIONS = {
    "1": "AI 行业新闻",
    "2": "AI 产品与案例",
    "3": "AI 技术与方法",
    "4": "城市活动与美食",
    "5": "育儿与家庭",
    "6": "认知与人生建议",
}
GOAL_OPTIONS = {
    "1": "跟进重要资讯，减少错过",
    "2": "系统学习知识，减少收藏后不看",
    "3": "发现值得体验的地点或活动",
    "4": "沉淀长期有价值的观点",
}
MAX_TOPICS = 10
MAX_CUSTOM_TOPIC_LENGTH = 30
INVITATION_TEXT = """为了让后续整理更贴合你，我可以用 3 个问题了解你的偏好，大约需要 30 秒。

发送“开始引导”继续，或发送“跳过引导”暂时跳过。"""


@dataclass(frozen=True)
class OnboardingReply:
    handled: bool
    text: str = ""


def get_or_create_profile(session: Session, user_id: str) -> UserProfile:
    profile = session.scalar(select(UserProfile).where(UserProfile.user_id == user_id))
    if profile:
        return profile
    profile = UserProfile(user_id=user_id)
    session.add(profile)
    session.flush()
    _record_change(session, profile, "profile_defaults_created")
    return profile


def invite_on_first_link(session: Session, user_id: str) -> str:
    profile = get_or_create_profile(session, user_id)
    if profile.onboarding_status != "not_invited":
        session.commit()
        return ""
    profile.onboarding_status = "invited"
    _record_change(session, profile, "onboarding_invitation_sent")
    session.commit()
    return INVITATION_TEXT


def handle_onboarding_message(
    session: Session, *, user_id: str, text: str
) -> OnboardingReply:
    normalized = text.strip()
    profile = get_or_create_profile(session, user_id)

    if normalized in {"开始引导", "完善偏好"}:
        profile.onboarding_status = "in_progress"
        profile.onboarding_step = "focus_topics"
        event_type = (
            "onboarding_restarted" if normalized == "完善偏好" else "onboarding_started"
        )
        return _save(session, profile, event_type, _topics_question())
    if normalized == "跳过引导":
        profile.onboarding_status = "skipped"
        profile.onboarding_step = ""
        return _save(session, profile, "onboarding_skipped", "已跳过引导。需要时发送“完善偏好”即可重新设置。")
    if profile.onboarding_status != "in_progress":
        session.commit()
        return OnboardingReply(False)

    if profile.onboarding_step == "focus_topics":
        topics, error = _parse_topics(normalized)
        if error:
            session.commit()
            return OnboardingReply(True, error)
        profile.focus_topics = topics
        profile.onboarding_step = "primary_goal"
        return _save(session, profile, "onboarding_focus_topics_saved", _goal_question())
    if profile.onboarding_step == "primary_goal":
        goal = GOAL_OPTIONS.get(normalized)
        if not goal:
            session.commit()
            return OnboardingReply(True, "请选择一个数字：1、2、3 或 4。")
        profile.primary_goal = goal
        profile.onboarding_step = "delivery_time_strategy"
        return _save(session, profile, "onboarding_primary_goal_saved", _time_question())
    if profile.onboarding_step == "delivery_time_strategy":
        if normalized == "1":
            preference = get_or_create_preferences(session, user_id)
            preference.quick_digest_time = "08:30"
            preference.nightly_learning_time = "20:30"
            preference.guided_edit_step = ""
            profile.onboarding_status = "completed"
            profile.onboarding_step = ""
            return _save(
                session,
                profile,
                "onboarding_default_time_selected",
                "引导已完成。后续我会按你的偏好整理内容。\n早间简报：08:30\n晚间学习：20:30",
            )
        if normalized == "2":
            preference = get_or_create_preferences(session, user_id)
            preference.guided_edit_step = "choose_delivery"
            profile.onboarding_status = "completed"
            profile.onboarding_step = ""
            return _save(
                session,
                profile,
                "onboarding_custom_time_selected",
                "画像偏好已保存。接下来设置推送时间。\n\n"
                "你想修改哪项？\n- 早间简报\n- 晚间学习\n\n"
                "发送“取消修改”可退出。",
            )
        session.commit()
        return OnboardingReply(True, "请选择一个数字：1 或 2。")

    session.commit()
    return OnboardingReply(False)


def _parse_topics(text: str) -> tuple[list[str], str]:
    labels = sorted(TOPIC_OPTIONS.values(), key=len, reverse=True)
    pattern = "|".join(re.escape(label) for label in labels) + r"|\S+"
    tokens = re.findall(pattern, text)
    topics: list[str] = []
    for token in tokens:
        topic = TOPIC_OPTIONS.get(token, token).strip()
        if not topic:
            continue
        if (
            token not in TOPIC_OPTIONS
            and token not in TOPIC_OPTIONS.values()
            and len(topic) > MAX_CUSTOM_TOPIC_LENGTH
        ):
            return [], "自定义主题最多 30 个字符，请精简后重新发送。"
        if topic not in topics:
            topics.append(topic)
    if not topics:
        return [], "请至少选择或填写一个主题。"
    if len(topics) > MAX_TOPICS:
        return [], "主题最多选择 10 个，请精简后重新发送。"
    return topics, ""


def _save(
    session: Session,
    profile: UserProfile,
    event_type: str,
    reply: str,
) -> OnboardingReply:
    _record_change(session, profile, event_type)
    if profile.onboarding_status == "completed":
        _record_change(session, profile, "onboarding_completed")
    session.commit()
    return OnboardingReply(True, reply)


def _record_change(session: Session, profile: UserProfile, event_type: str) -> None:
    metadata = {
        "user_id": profile.user_id,
        "focus_topics": profile.focus_topics,
        "primary_goal": profile.primary_goal,
        "onboarding_status": profile.onboarding_status,
        "onboarding_step": profile.onboarding_step,
    }
    record_trace(session, stage="context", event_type=event_type, metadata=metadata)
    record_audit(
        session,
        actor=profile.user_id,
        action=event_type,
        entity_type="user_profile",
        entity_id=str(profile.id),
        metadata=metadata,
    )


def _topics_question() -> str:
    return """第 1/3 题
你最希望我帮你留意哪些内容？可多选，用空格分隔；也可以直接补充自定义主题。

1. AI 行业新闻
2. AI 产品与案例
3. AI 技术与方法
4. 城市活动与美食
5. 育儿与家庭
6. 认知与人生建议"""


def _goal_question() -> str:
    return """第 2/3 题
你最希望我优先帮你解决什么？请选择一个数字。

1. 跟进重要资讯，减少错过
2. 系统学习知识，减少收藏后不看
3. 发现值得体验的地点或活动
4. 沉淀长期有价值的观点"""


def _time_question() -> str:
    return """第 3/3 题
是否使用默认推送时间？
早间简报 08:30，晚间学习 20:30

1. 使用默认时间
2. 自定义时间"""
