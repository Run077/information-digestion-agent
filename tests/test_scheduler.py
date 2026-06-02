from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.jobs.scheduler import (
    enqueue_due_nightly_learning_jobs,
    enqueue_due_quick_awareness_jobs,
)
from app.models.base import Base
from app.models.job import Job
from app.models.message import ChannelMessage
from app.models.preference import UserPreference

SHANGHAI = ZoneInfo("Asia/Shanghai")


def _session_local() -> sessionmaker:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)


def test_scheduler_enqueues_once_after_2030() -> None:
    session_local = _session_local()
    with session_local() as session:
        session.add(
            ChannelMessage(
                channel="feishu",
                external_message_id="om_123",
                chat_id="oc_123",
                sender_id="ou_123",
                message_type="text",
                text="hello",
            )
        )
        session.commit()

        assert enqueue_due_nightly_learning_jobs(
            session, now=datetime(2026, 6, 2, 20, 29, tzinfo=SHANGHAI)
        ) == 0
        assert enqueue_due_nightly_learning_jobs(
            session, now=datetime(2026, 6, 2, 20, 30, tzinfo=SHANGHAI)
        ) == 1
        assert enqueue_due_nightly_learning_jobs(
            session, now=datetime(2026, 6, 2, 21, 0, tzinfo=SHANGHAI)
        ) == 0
        assert len(session.scalars(select(Job)).all()) == 1


def test_quick_digest_scheduler_enqueues_once_after_0830() -> None:
    session_local = _session_local()
    with session_local() as session:
        session.add(
            ChannelMessage(
                channel="feishu",
                external_message_id="om_123",
                chat_id="oc_123",
                sender_id="ou_123",
                message_type="text",
                text="hello",
            )
        )
        session.commit()

        assert enqueue_due_quick_awareness_jobs(
            session, now=datetime(2026, 6, 2, 8, 29, tzinfo=SHANGHAI)
        ) == 0
        assert enqueue_due_quick_awareness_jobs(
            session, now=datetime(2026, 6, 2, 8, 30, tzinfo=SHANGHAI)
        ) == 1
        assert enqueue_due_quick_awareness_jobs(
            session, now=datetime(2026, 6, 2, 9, 0, tzinfo=SHANGHAI)
        ) == 0


def test_scheduler_uses_user_configured_times() -> None:
    session_local = _session_local()
    with session_local() as session:
        session.add_all(
            [
                ChannelMessage(
                    channel="feishu",
                    external_message_id="om_123",
                    chat_id="oc_123",
                    sender_id="ou_123",
                    message_type="text",
                    text="hello",
                ),
                UserPreference(
                    user_id="ou_123",
                    quick_digest_time="09:15",
                    nightly_learning_time="21:45",
                ),
            ]
        )
        session.commit()

        assert enqueue_due_quick_awareness_jobs(
            session, now=datetime(2026, 6, 2, 9, 14, tzinfo=SHANGHAI)
        ) == 0
        assert enqueue_due_quick_awareness_jobs(
            session, now=datetime(2026, 6, 2, 9, 15, tzinfo=SHANGHAI)
        ) == 1
        assert enqueue_due_nightly_learning_jobs(
            session, now=datetime(2026, 6, 2, 21, 44, tzinfo=SHANGHAI)
        ) == 0
        assert enqueue_due_nightly_learning_jobs(
            session, now=datetime(2026, 6, 2, 21, 45, tzinfo=SHANGHAI)
        ) == 1
