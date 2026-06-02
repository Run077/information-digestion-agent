import asyncio
from datetime import date

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.models.base import Base
from app.models.content import Content
from app.models.delivery import Delivery
from app.models.learning import LearningQuestion
from app.services.delivery_service import deliver_nightly_learning


def _session_local() -> sessionmaker:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)


def _add_content(session, *, url: str = "https://mp.weixin.qq.com/s/abc") -> Content:
    content = Content(
        user_id="ou_123",
        original_url=url,
        normalized_url=url,
        source_platform="wechat_article",
        source_type="direct",
        title="Harness 教程",
        source_text="完整正文",
        confidence_level="A",
        confidence_reason="Full source recovered.",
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
    return content


def test_test_delivery_sends_first_question_and_records_delivery() -> None:
    session_local = _session_local()
    sent = []

    async def send_text(chat_id: str, text: str) -> None:
        sent.append((chat_id, text))

    with session_local() as session:
        _add_content(session)
        delivery = asyncio.run(
            deliver_nightly_learning(
                session,
                user_id="ou_123",
                chat_id="oc_123",
                delivery_date=date(2026, 6, 2),
                send_text=send_text,
                is_test=True,
            )
        )

        assert delivery is not None
        assert delivery.status == "sent"
        assert "第 1/3 题" in sent[0][1]
        assert "参考答案" not in sent[0][1]


def test_formal_delivery_occurs_at_most_once_per_day() -> None:
    session_local = _session_local()

    async def send_text(chat_id: str, text: str) -> None:
        return None

    with session_local() as session:
        _add_content(session)
        first = asyncio.run(
            deliver_nightly_learning(
                session,
                user_id="ou_123",
                chat_id="oc_123",
                delivery_date=date(2026, 6, 2),
                send_text=send_text,
            )
        )
        second = asyncio.run(
            deliver_nightly_learning(
                session,
                user_id="ou_123",
                chat_id="oc_123",
                delivery_date=date(2026, 6, 2),
                send_text=send_text,
            )
        )

        assert first is not None
        assert second is None
        assert len(session.scalars(select(Delivery)).all()) == 1


def test_test_delivery_can_repeat_during_active_session() -> None:
    session_local = _session_local()
    sent = []

    async def send_text(chat_id: str, text: str) -> None:
        sent.append(text)

    with session_local() as session:
        _add_content(session)
        for _ in range(2):
            delivery = asyncio.run(
                deliver_nightly_learning(
                    session,
                    user_id="ou_123",
                    chat_id="oc_123",
                    delivery_date=date(2026, 6, 2),
                    send_text=send_text,
                    is_test=True,
                )
            )
            assert delivery is not None

        assert len(session.scalars(select(Delivery)).all()) == 2
        assert sent[0] == sent[1]
