from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.models.audit import AuditEvent
from app.models.base import Base
from app.models.preference import UserPreference
from app.models.profile import UserProfile
from app.models.trace import TraceEvent
from app.services.onboarding_service import (
    handle_onboarding_message,
    invite_on_first_link,
)


def _session_local() -> sessionmaker:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)


def test_first_link_invites_once() -> None:
    session_local = _session_local()
    with session_local() as session:
        first = invite_on_first_link(session, "ou_123")
        second = invite_on_first_link(session, "ou_123")

        profile = session.scalar(select(UserProfile))
        assert "3 个问题" in first
        assert second == ""
        assert profile is not None
        assert profile.onboarding_status == "invited"
        assert session.scalar(
            select(AuditEvent).where(AuditEvent.action == "onboarding_invitation_sent")
        )


def test_three_question_onboarding_saves_profile_and_default_times() -> None:
    session_local = _session_local()
    with session_local() as session:
        started = handle_onboarding_message(
            session, user_id="ou_123", text="开始引导"
        )
        topics = handle_onboarding_message(
            session, user_id="ou_123", text="1 2 2 3 篮球"
        )
        goal = handle_onboarding_message(session, user_id="ou_123", text="2")
        completed = handle_onboarding_message(session, user_id="ou_123", text="1")

        profile = session.scalar(select(UserProfile))
        preference = session.scalar(select(UserPreference))
        assert "第 1/3 题" in started.text
        assert "第 2/3 题" in topics.text
        assert "第 3/3 题" in goal.text
        assert "引导已完成" in completed.text
        assert profile is not None
        assert profile.focus_topics == [
            "AI 行业新闻",
            "AI 产品与案例",
            "AI 技术与方法",
            "篮球",
        ]
        assert profile.primary_goal == "系统学习知识，减少收藏后不看"
        assert profile.onboarding_status == "completed"
        assert profile.onboarding_step == ""
        assert preference is not None
        assert preference.quick_digest_time == "08:30"
        assert preference.nightly_learning_time == "20:30"
        assert session.scalar(
            select(TraceEvent).where(TraceEvent.event_type == "onboarding_completed")
        )


def test_invalid_answers_preserve_step_and_topic_limits() -> None:
    session_local = _session_local()
    with session_local() as session:
        handle_onboarding_message(session, user_id="ou_123", text="开始引导")
        too_long = handle_onboarding_message(
            session, user_id="ou_123", text="自定义主题" * 8
        )
        too_many = handle_onboarding_message(
            session,
            user_id="ou_123",
            text="1 2 3 4 5 6 a b c d e",
        )
        profile = session.scalar(select(UserProfile))

        assert "最多 30 个字符" in too_long.text
        assert "最多选择 10 个" in too_many.text
        assert profile is not None
        assert profile.onboarding_step == "focus_topics"

        handle_onboarding_message(session, user_id="ou_123", text="1")
        invalid_goal = handle_onboarding_message(session, user_id="ou_123", text="5")
        assert "1、2、3 或 4" in invalid_goal.text
        assert profile.onboarding_step == "primary_goal"


def test_full_preset_topic_labels_are_preserved() -> None:
    session_local = _session_local()
    with session_local() as session:
        handle_onboarding_message(session, user_id="ou_123", text="开始引导")
        handle_onboarding_message(
            session,
            user_id="ou_123",
            text="AI 技术与方法 AI 行业新闻 AI 产品与案例 城市活动与美食 育儿与家庭 认知与人生建议",
        )

        profile = session.scalar(select(UserProfile))
        assert profile is not None
        assert profile.focus_topics == [
            "AI 技术与方法",
            "AI 行业新闻",
            "AI 产品与案例",
            "城市活动与美食",
            "育儿与家庭",
            "认知与人生建议",
        ]


def test_skip_prevents_repeat_invitation_and_restart_is_allowed() -> None:
    session_local = _session_local()
    with session_local() as session:
        invite_on_first_link(session, "ou_123")
        skipped = handle_onboarding_message(session, user_id="ou_123", text="跳过引导")
        repeated = invite_on_first_link(session, "ou_123")
        restarted = handle_onboarding_message(
            session, user_id="ou_123", text="完善偏好"
        )

        profile = session.scalar(select(UserProfile))
        assert "已跳过引导" in skipped.text
        assert repeated == ""
        assert "第 1/3 题" in restarted.text
        assert profile is not None
        assert profile.onboarding_status == "in_progress"
        assert profile.onboarding_step == "focus_topics"


def test_custom_time_selection_enters_existing_guided_edit_flow() -> None:
    session_local = _session_local()
    with session_local() as session:
        handle_onboarding_message(session, user_id="ou_123", text="开始引导")
        handle_onboarding_message(session, user_id="ou_123", text="1")
        handle_onboarding_message(session, user_id="ou_123", text="1")
        completed = handle_onboarding_message(session, user_id="ou_123", text="2")

        profile = session.scalar(select(UserProfile))
        preference = session.scalar(select(UserPreference))
        assert "接下来设置推送时间" in completed.text
        assert profile is not None
        assert profile.onboarding_status == "completed"
        assert preference is not None
        assert preference.guided_edit_step == "choose_delivery"
