from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.channels.base import IncomingMessage
from app.channels.base import IncomingAction
from app.models.audit import AuditEvent
from app.models.base import Base
from app.models.content import Content
from app.models.delivery import Delivery
from app.models.feedback import FeedbackEvent
from app.models.job import Job
from app.models.learning import LearningQuestion
from app.models.profile import UserProfile
from app.models.trace import TraceEvent
import app.channels.feishu_runner as runner
from app.models.base import utc_now
from datetime import date, datetime
from zoneinfo import ZoneInfo


class FakeFeishuChannel:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []
        self.cards: list[tuple[str, dict]] = []

    async def send_text(self, chat_id: str, reply: str) -> None:
        self.sent.append((chat_id, reply))

    async def send_card(self, chat_id: str, card: dict) -> None:
        self.cards.append((chat_id, card))


def test_link_submission_is_acknowledged_and_enqueued(monkeypatch) -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(runner, "SessionLocal", session_local)
    channel = FakeFeishuChannel()
    monkeypatch.setattr(runner, "feishu_channel", channel, raising=False)
    message = IncomingMessage(
        channel="feishu",
        external_message_id="om_123",
        chat_id="oc_123",
        sender_id="ou_123",
        message_type="text",
        text="https://mp.weixin.qq.com/s/abc",
    )

    import asyncio

    asyncio.run(runner.handle_feishu_message(message))

    with session_local() as session:
        job = session.scalar(select(Job))
        trace = session.scalar(
            select(TraceEvent).where(
                TraceEvent.event_type == "link_processing_enqueued"
            )
        )
        audit = session.scalar(
            select(AuditEvent).where(
                AuditEvent.action == "link_processing_enqueued"
            )
        )
        assert channel.sent == [
            ("oc_123", "已收下，正在整理。"),
            (
                "oc_123",
                "为了让后续整理更贴合你，我可以用 3 个问题了解你的偏好，大约需要 30 秒。\n\n"
                "发送“开始引导”继续，或发送“跳过引导”暂时跳过。",
            ),
        ]
        assert job is not None
        assert job.job_type == "process_link"
        assert job.payload["user_id"] == "ou_123"
        assert trace is not None
        assert audit is not None


def test_later_link_does_not_repeat_invitation(monkeypatch) -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(runner, "SessionLocal", session_local)
    channel = FakeFeishuChannel()
    monkeypatch.setattr(runner, "feishu_channel", channel, raising=False)

    import asyncio

    for index in range(2):
        asyncio.run(
            runner.handle_feishu_message(
                IncomingMessage(
                    channel="feishu",
                    external_message_id=f"om_{index}",
                    chat_id="oc_123",
                    sender_id="ou_123",
                    message_type="text",
                    text=f"https://mp.weixin.qq.com/s/{index}",
                )
            )
        )

    assert channel.sent.count(("oc_123", "已收下，正在整理。")) == 2
    assert sum("3 个问题" in text for _, text in channel.sent) == 1


def test_url_during_onboarding_is_enqueued_without_advancing_step(monkeypatch) -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(runner, "SessionLocal", session_local)
    channel = FakeFeishuChannel()
    monkeypatch.setattr(runner, "feishu_channel", channel, raising=False)

    with session_local() as session:
        session.add(
            UserProfile(
                user_id="ou_123",
                onboarding_status="in_progress",
                onboarding_step="focus_topics",
            )
        )
        session.commit()

    import asyncio

    asyncio.run(
        runner.handle_feishu_message(
            IncomingMessage(
                channel="feishu",
                external_message_id="om_url",
                chat_id="oc_123",
                sender_id="ou_123",
                message_type="text",
                text="https://mp.weixin.qq.com/s/abc",
            )
        )
    )

    with session_local() as session:
        profile = session.scalar(select(UserProfile))
        assert profile is not None
        assert profile.onboarding_step == "focus_topics"
        assert session.scalar(select(Job)) is not None
        assert channel.sent == [("oc_123", "已收下，正在整理。")]


def test_help_during_onboarding_does_not_become_topic_answer(monkeypatch) -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(runner, "SessionLocal", session_local)
    channel = FakeFeishuChannel()
    monkeypatch.setattr(runner, "feishu_channel", channel, raising=False)

    with session_local() as session:
        session.add(
            UserProfile(
                user_id="ou_123",
                onboarding_status="in_progress",
                onboarding_step="focus_topics",
            )
        )
        session.commit()

    import asyncio

    asyncio.run(
        runner.handle_feishu_message(
            IncomingMessage(
                channel="feishu",
                external_message_id="om_help",
                chat_id="oc_123",
                sender_id="ou_123",
                message_type="text",
                text="帮助",
            )
        )
    )

    with session_local() as session:
        profile = session.scalar(select(UserProfile))
        assert profile is not None
        assert profile.focus_topics == []
        assert profile.onboarding_step == "focus_topics"
        assert "当前可用指令" in channel.sent[0][1]


def test_version_command_returns_runtime_status(monkeypatch) -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(runner, "SessionLocal", session_local)
    channel = FakeFeishuChannel()
    monkeypatch.setattr(runner, "feishu_channel", channel, raising=False)

    import asyncio

    asyncio.run(
        runner.handle_feishu_message(
            IncomingMessage(
                channel="feishu",
                external_message_id="om_version",
                chat_id="oc_123",
                sender_id="ou_123",
                message_type="text",
                text="版本",
            )
        )
    )

    assert len(channel.sent) == 1
    assert "当前运行版本" in channel.sent[0][1]
    assert "卡片功能：已加载" in channel.sent[0][1]


def test_feedback_command_records_delivery_feedback(monkeypatch) -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(runner, "SessionLocal", session_local)
    channel = FakeFeishuChannel()
    monkeypatch.setattr(runner, "feishu_channel", channel, raising=False)
    with session_local() as session:
        session.add(
            Content(
                id=1,
                user_id="ou_123",
                original_url="https://example.com/1",
                normalized_url="https://example.com/1",
                source_platform="wechat_article",
                source_type="direct",
                title="资讯",
                source_text="正文",
                confidence_level="A",
                confidence_reason="ok",
                queue_type="quick_awareness",
            )
        )
        session.add(
            Delivery(
                user_id="ou_123",
                content_id=None,
                learning_session_id=None,
                delivery_type="quick_awareness_digest_test",
                delivery_date=date(2026, 6, 3),
                chat_id="oc_123",
                status="sent",
                sent_at=utc_now(),
                payload_json={"content_ids": [1]},
            )
        )
        session.commit()

    import asyncio

    asyncio.run(
        runner.handle_feishu_message(
            IncomingMessage(
                channel="feishu",
                external_message_id="om_feedback",
                chat_id="oc_123",
                sender_id="ou_123",
                message_type="text",
                text="有用 1",
            )
        )
    )

    with session_local() as session:
        event = session.scalar(select(FeedbackEvent))
        assert event is not None
        assert event.feedback_type == "useful"
        assert channel.sent == [("oc_123", "已记录：第 1 条，有用。")]


def test_link_during_pending_category_correction_is_not_blocked(monkeypatch) -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(runner, "SessionLocal", session_local)
    channel = FakeFeishuChannel()
    monkeypatch.setattr(runner, "feishu_channel", channel, raising=False)
    with session_local() as session:
        session.add(
            Content(
                id=1,
                user_id="ou_123",
                original_url="https://example.com/1",
                normalized_url="https://example.com/1",
                source_platform="wechat_article",
                source_type="direct",
                title="资讯",
                source_text="正文",
                confidence_level="A",
                confidence_reason="ok",
                queue_type="quick_awareness",
            )
        )
        session.add(
            Delivery(
                id=1,
                user_id="ou_123",
                content_id=None,
                learning_session_id=None,
                delivery_type="quick_awareness_digest_test",
                delivery_date=date(2026, 6, 3),
                chat_id="oc_123",
                status="sent",
                sent_at=utc_now(),
                payload_json={"content_ids": [1]},
            )
        )
        session.add(
            FeedbackEvent(
                user_id="ou_123",
                content_id=1,
                delivery_id=1,
                delivery_type="quick_awareness_digest_test",
                feedback_type="wrong_category",
                position=1,
                status="pending_correction",
                raw_text="分类不对 1",
            )
        )
        session.add(
            UserProfile(
                user_id="ou_123",
                onboarding_status="completed",
                onboarding_step="",
            )
        )
        session.commit()

    import asyncio

    asyncio.run(
        runner.handle_feishu_message(
            IncomingMessage(
                channel="feishu",
                external_message_id="om_link_pending",
                chat_id="oc_123",
                sender_id="ou_123",
                message_type="text",
                text="https://mp.weixin.qq.com/s/new",
            )
        )
    )

    with session_local() as session:
        assert session.scalar(select(Job)) is not None
        pending = session.scalar(select(FeedbackEvent))
        assert pending is not None
        assert pending.status == "pending_correction"
        assert channel.sent == [("oc_123", "已收下，正在整理。")]


def test_menu_action_routes_to_settings(monkeypatch) -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(runner, "SessionLocal", session_local)
    channel = FakeFeishuChannel()
    monkeypatch.setattr(runner, "feishu_channel", channel, raising=False)

    import asyncio

    asyncio.run(
        runner.handle_feishu_action(
            IncomingAction(
                channel="feishu",
                external_event_id="evt_settings",
                chat_id="oc_123",
                sender_id="ou_123",
                action_source="menu",
                action_key="view_settings",
            )
        )
    )

    assert channel.sent == []
    assert len(channel.cards) == 1
    assert channel.cards[0][1]["header"]["title"]["content"] == "当前设置"
    with session_local() as session:
        assert session.scalar(
            select(TraceEvent).where(TraceEvent.event_type == "feishu_action_routed")
        )


def test_menu_action_without_chat_id_uses_latest_user_chat(monkeypatch) -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(runner, "SessionLocal", session_local)
    channel = FakeFeishuChannel()
    monkeypatch.setattr(runner, "feishu_channel", channel, raising=False)

    import asyncio

    asyncio.run(
        runner.handle_feishu_message(
            IncomingMessage(
                channel="feishu",
                external_message_id="om_recent",
                chat_id="oc_123",
                sender_id="ou_123",
                message_type="text",
                text="帮助",
            )
        )
    )
    asyncio.run(
        runner.handle_feishu_action(
            IncomingAction(
                channel="feishu",
                external_event_id="evt_settings_no_chat",
                chat_id="",
                sender_id="ou_123",
                action_source="menu",
                action_key="view_settings",
            )
        )
    )

    assert channel.sent[0][0] == "oc_123"
    assert channel.cards[0][0] == "oc_123"
    assert channel.cards[0][1]["header"]["title"]["content"] == "当前设置"


def test_text_settings_command_sends_settings_card(monkeypatch) -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(runner, "SessionLocal", session_local)
    channel = FakeFeishuChannel()
    monkeypatch.setattr(runner, "feishu_channel", channel, raising=False)

    import asyncio

    asyncio.run(
        runner.handle_feishu_message(
            IncomingMessage(
                channel="feishu",
                external_message_id="om_settings_text",
                chat_id="oc_123",
                sender_id="ou_123",
                message_type="text",
                text="查看设置",
            )
        )
    )

    assert channel.sent == []
    assert len(channel.cards) == 1
    actions = [
        button["value"]["action"]
        for element in channel.cards[0][1]["elements"]
        if element["tag"] == "action"
        for button in element["actions"]
    ]
    assert actions == ["switch_quiet_mode", "switch_active_mode", "modify_delivery_time"]


def test_text_onboarding_command_sends_onboarding_card(monkeypatch) -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(runner, "SessionLocal", session_local)
    channel = FakeFeishuChannel()
    monkeypatch.setattr(runner, "feishu_channel", channel, raising=False)

    import asyncio

    asyncio.run(
        runner.handle_feishu_message(
            IncomingMessage(
                channel="feishu",
                external_message_id="om_onboarding_text",
                chat_id="oc_123",
                sender_id="ou_123",
                message_type="text",
                text="完善偏好",
            )
        )
    )

    assert channel.sent == []
    assert len(channel.cards) == 1
    assert channel.cards[0][1]["header"]["title"]["content"] == "完善偏好"
    actions = [
        button["value"]
        for element in channel.cards[0][1]["elements"]
        if element["tag"] == "action"
        for button in element["actions"]
    ]
    assert actions[0] == {"action": "send_text", "text": "1"}
    assert len(actions) == 6


def test_onboarding_card_action_advances_to_next_question_card(monkeypatch) -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(runner, "SessionLocal", session_local)
    channel = FakeFeishuChannel()
    monkeypatch.setattr(runner, "feishu_channel", channel, raising=False)

    import asyncio

    asyncio.run(
        runner.handle_feishu_message(
            IncomingMessage(
                channel="feishu",
                external_message_id="om_onboarding_start",
                chat_id="oc_123",
                sender_id="ou_123",
                message_type="text",
                text="完善偏好",
            )
        )
    )
    asyncio.run(
        runner.handle_feishu_action(
            IncomingAction(
                channel="feishu",
                external_event_id="evt_onboarding_answer_1",
                chat_id="oc_123",
                sender_id="ou_123",
                action_source="card",
                action_key="send_text",
                value={"text": "1"},
            )
        )
    )

    assert channel.sent == []
    assert len(channel.cards) == 2
    assert channel.cards[1][1]["header"]["title"]["content"] == "完善偏好"
    assert "第 2/3 题" in channel.cards[1][1]["elements"][0]["text"]["content"]


def test_text_quick_awareness_command_sends_digest_card(monkeypatch) -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(runner, "SessionLocal", session_local)
    channel = FakeFeishuChannel()
    monkeypatch.setattr(runner, "feishu_channel", channel, raising=False)
    _add_quick_awareness_content(session_local)

    import asyncio

    asyncio.run(
        runner.handle_feishu_message(
            IncomingMessage(
                channel="feishu",
                external_message_id="om_quick_text",
                chat_id="oc_123",
                sender_id="ou_123",
                message_type="text",
                text="快速知晓",
            )
        )
    )

    assert channel.sent == []
    assert len(channel.cards) == 1
    assert channel.cards[0][1]["header"]["title"]["content"] == "快速知晓"


def test_menu_action_starts_learning_with_card(monkeypatch) -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(runner, "SessionLocal", session_local)
    channel = FakeFeishuChannel()
    monkeypatch.setattr(runner, "feishu_channel", channel, raising=False)
    _add_deep_learning_content(session_local)

    import asyncio

    asyncio.run(
        runner.handle_feishu_action(
            IncomingAction(
                channel="feishu",
                external_event_id="evt_start_learning",
                chat_id="oc_123",
                sender_id="ou_123",
                action_source="menu",
                action_key="start_learning",
            )
        )
    )

    assert channel.sent == []
    assert len(channel.cards) == 1
    assert channel.cards[0][1]["header"]["title"]["content"] == "深度学习"
    button_values = [
        button["value"]["action"]
        for element in channel.cards[0][1]["elements"]
        if element["tag"] == "action"
        for button in element["actions"]
    ]
    assert button_values == ["reveal_answer", "end_learning"]


def test_learning_card_action_reveals_answer_card(monkeypatch) -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(runner, "SessionLocal", session_local)
    channel = FakeFeishuChannel()
    monkeypatch.setattr(runner, "feishu_channel", channel, raising=False)
    _add_deep_learning_content(session_local)

    import asyncio

    asyncio.run(
        runner.handle_feishu_action(
            IncomingAction(
                channel="feishu",
                external_event_id="evt_start",
                chat_id="oc_123",
                sender_id="ou_123",
                action_source="menu",
                action_key="start_learning",
            )
        )
    )
    asyncio.run(
        runner.handle_feishu_action(
            IncomingAction(
                channel="feishu",
                external_event_id="evt_answer",
                chat_id="oc_123",
                sender_id="ou_123",
                action_source="card",
                action_key="reveal_answer",
            )
        )
    )

    assert len(channel.cards) == 2
    assert "第 1 题参考答案" in channel.cards[1][1]["header"]["title"]["content"]
    actions = [
        button["value"]["action"]
        for element in channel.cards[1][1]["elements"]
        if element["tag"] == "action"
        for button in element["actions"]
    ]
    assert actions == ["next_question", "end_learning"]


def test_feedback_card_action_records_delivery_feedback(monkeypatch) -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(runner, "SessionLocal", session_local)
    channel = FakeFeishuChannel()
    monkeypatch.setattr(runner, "feishu_channel", channel, raising=False)
    with session_local() as session:
        session.add(
            Content(
                id=1,
                user_id="ou_123",
                original_url="https://example.com/1",
                normalized_url="https://example.com/1",
                source_platform="wechat_article",
                source_type="direct",
                title="资讯",
                source_text="正文",
                confidence_level="A",
                confidence_reason="ok",
                queue_type="quick_awareness",
            )
        )
        session.add(
            Delivery(
                user_id="ou_123",
                content_id=None,
                learning_session_id=None,
                delivery_type="quick_awareness_digest_test",
                delivery_date=date(2026, 6, 3),
                chat_id="oc_123",
                status="sent",
                sent_at=utc_now(),
                payload_json={"content_ids": [1]},
            )
        )
        session.commit()

    import asyncio

    asyncio.run(
        runner.handle_feishu_action(
            IncomingAction(
                channel="feishu",
                external_event_id="evt_feedback_useful",
                chat_id="oc_123",
                sender_id="ou_123",
                action_source="card",
                action_key="feedback_useful",
                value={"position": 1},
            )
        )
    )

    with session_local() as session:
        event = session.scalar(select(FeedbackEvent))
        assert event is not None
        assert event.feedback_type == "useful"
        assert channel.sent == [("oc_123", "已记录：第 1 条，有用。")]


def _add_deep_learning_content(session_local) -> None:
    with session_local() as session:
        content = Content(
            user_id="ou_123",
            original_url="https://mp.weixin.qq.com/s/learn",
            normalized_url="https://mp.weixin.qq.com/s/learn",
            source_platform="wechat_article",
            source_type="direct",
            title="Harness 教程",
            source_text="完整正文",
            confidence_level="A",
            confidence_reason="ok",
            queue_type="deep_learning",
        )
        session.add(content)
        session.flush()
        for position in range(1, 4):
            session.add(
                LearningQuestion(
                    content_id=content.id,
                    position=position,
                    question=f"问题 {position}",
                    answer=f"答案 {position}",
                    citation_text=f"依据 {position}",
                    citation_start=0,
                    citation_end=1,
                    verification_status="verified",
                )
            )
        session.commit()


def _add_quick_awareness_content(session_local) -> None:
    with session_local() as session:
        session.add(
            Content(
                user_id="ou_123",
                original_url="https://mp.weixin.qq.com/s/news",
                normalized_url="https://mp.weixin.qq.com/s/news",
                source_platform="wechat_article",
                source_type="direct",
                title="AI 新闻",
                source_text="完整正文",
                confidence_level="A",
                confidence_reason="ok",
                queue_type="quick_awareness",
                value_score=75,
                timeliness_score=90,
                summary="一条值得快速了解的 AI 新闻。",
                created_at=datetime.combine(
                    date.today(),
                    datetime.min.time(),
                    tzinfo=ZoneInfo("Asia/Shanghai"),
                ),
            )
        )
        session.commit()
