from datetime import date, timedelta

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.models.audit import AuditEvent
from app.models.base import Base, utc_now
from app.models.content import Content
from app.models.delivery import Delivery
from app.models.feedback import FeedbackEvent
from app.models.trace import TraceEvent
from app.services.feedback_service import handle_feedback_message


def _session_local() -> sessionmaker:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)


def _add_content(session, item_id: int) -> None:
    session.add(
        Content(
            id=item_id,
            user_id="ou_123",
            original_url=f"https://example.com/{item_id}",
            normalized_url=f"https://example.com/{item_id}",
            source_platform="wechat_article",
            source_type="direct",
            title=f"内容 {item_id}",
            source_text="正文",
            confidence_level="A",
            confidence_reason="ok",
            queue_type="quick_awareness",
        )
    )


def _add_quick_delivery(session, *, sent_days_ago: int = 0) -> Delivery:
    for item_id in (1, 2, 3):
        _add_content(session, item_id)
    delivery = Delivery(
        user_id="ou_123",
        content_id=None,
        learning_session_id=None,
        delivery_type="quick_awareness_digest_test",
        delivery_date=date(2026, 6, 3),
        chat_id="oc_123",
        status="sent",
        sent_at=utc_now() - timedelta(days=sent_days_ago),
        payload_json={"content_ids": [1, 2, 3]},
    )
    session.add(delivery)
    session.commit()
    return delivery


def _add_learning_delivery(session) -> Delivery:
    _add_content(session, 9)
    delivery = Delivery(
        user_id="ou_123",
        content_id=9,
        learning_session_id=1,
        delivery_type="nightly_learning_test",
        delivery_date=date(2026, 6, 3),
        chat_id="oc_123",
        status="sent",
        sent_at=utc_now(),
        payload_json={"text": "学习题"},
    )
    session.add(delivery)
    session.commit()
    return delivery


def test_quick_awareness_feedback_by_position_records_event() -> None:
    session_local = _session_local()
    with session_local() as session:
        delivery = _add_quick_delivery(session)

        reply = handle_feedback_message(session, user_id="ou_123", text="没用 2")

        event = session.scalar(select(FeedbackEvent))
        assert reply.text == "已记录：第 2 条，没用。"
        assert event is not None
        assert event.delivery_id == delivery.id
        assert event.content_id == 2
        assert event.feedback_type == "not_useful"
        assert event.position == 2
        assert session.scalar(
            select(TraceEvent).where(TraceEvent.event_type == "feedback_recorded")
        )
        assert session.scalar(
            select(AuditEvent).where(AuditEvent.action == "feedback_recorded")
        )


def test_deep_learning_feedback_without_position_uses_position_one() -> None:
    session_local = _session_local()
    with session_local() as session:
        _add_learning_delivery(session)

        reply = handle_feedback_message(session, user_id="ou_123", text="有用")

        event = session.scalar(select(FeedbackEvent))
        assert reply.text == "已记录：第 1 条，有用。"
        assert event is not None
        assert event.content_id == 9
        assert event.position == 1


def test_no_position_defaults_to_latest_digest_first_item() -> None:
    session_local = _session_local()
    with session_local() as session:
        _add_quick_delivery(session)

        reply = handle_feedback_message(session, user_id="ou_123", text="不感兴趣")

        event = session.scalar(select(FeedbackEvent))
        assert reply.text == "已记录：第 1 条，不感兴趣。"
        assert event is not None
        assert event.content_id == 1


def test_feedback_window_and_position_errors() -> None:
    session_local = _session_local()
    with session_local() as session:
        _add_quick_delivery(session, sent_days_ago=8)

        no_recent = handle_feedback_message(session, user_id="ou_123", text="有用")
        assert no_recent.text == "最近没有可反馈的推送内容。"

    session_local = _session_local()
    with session_local() as session:
        _add_quick_delivery(session)
        out_of_range = handle_feedback_message(session, user_id="ou_123", text="有用 5")
        assert out_of_range.text == "没有找到第 5 条可反馈内容。"


def test_category_correction_pending_and_completion() -> None:
    session_local = _session_local()
    with session_local() as session:
        _add_quick_delivery(session)

        question = handle_feedback_message(session, user_id="ou_123", text="分类不对 3")
        invalid = handle_feedback_message(session, user_id="ou_123", text="9")
        completed = handle_feedback_message(session, user_id="ou_123", text="2")

        event = session.scalar(select(FeedbackEvent))
        assert "第 3 条更应该归到哪一类" in question.text
        assert "第 3 条更应该归到哪一类" in invalid.text
        assert completed.text == "已记录：第 3 条，分类应为深度学习。"
        assert event is not None
        assert event.feedback_type == "wrong_category"
        assert event.status == "completed"
        assert event.correct_queue_type == "deep_learning"


def test_multiple_feedback_events_are_preserved() -> None:
    session_local = _session_local()
    with session_local() as session:
        _add_quick_delivery(session)

        handle_feedback_message(session, user_id="ou_123", text="有用 1")
        handle_feedback_message(session, user_id="ou_123", text="没用 1")

        assert len(session.scalars(select(FeedbackEvent)).all()) == 2
