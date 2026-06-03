import asyncio
from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.models.base import Base
from app.models.content import Content
from app.models.delivery import Delivery
from app.services.digest_service import deliver_quick_awareness_digest

SHANGHAI = ZoneInfo("Asia/Shanghai")


def _session_local() -> sessionmaker:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)


def _add_item(
    session,
    *,
    item_id: int,
    timeliness: int,
    value: int,
    confidence: str = "A",
) -> None:
    session.add(
        Content(
            id=item_id,
            user_id="ou_123",
            original_url=f"https://example.com/{item_id}",
            normalized_url=f"https://example.com/{item_id}",
            source_platform="wechat_article",
            source_type="direct",
            title=f"资讯 {item_id}",
            source_text="完整正文",
            confidence_level=confidence,
            confidence_reason="Reliable.",
            queue_type="quick_awareness",
            value_score=value,
            timeliness_score=timeliness,
            summary=f"摘要 {item_id}",
            created_at=datetime(2026, 6, 1, 12, item_id, tzinfo=SHANGHAI),
        )
    )


def test_digest_ranks_by_timeliness_and_limits_to_three() -> None:
    session_local = _session_local()
    sent = []

    async def send_text(chat_id: str, text: str) -> None:
        sent.append(text)

    with session_local() as session:
        _add_item(session, item_id=1, timeliness=80, value=90)
        _add_item(session, item_id=2, timeliness=95, value=50)
        _add_item(session, item_id=3, timeliness=80, value=95)
        _add_item(session, item_id=4, timeliness=70, value=99)
        session.commit()

        delivery = asyncio.run(
            deliver_quick_awareness_digest(
                session,
                user_id="ou_123",
                chat_id="oc_123",
                delivery_date=date(2026, 6, 2),
                send_text=send_text,
            )
        )

        assert delivery is not None
        assert delivery.payload_json["content_ids"] == [2, 3, 1]
        assert "昨天有 3 条" in sent[0]
        assert "资讯 4" not in sent[0]


def test_digest_can_send_card_with_feedback_buttons() -> None:
    session_local = _session_local()
    sent_text = []
    sent_cards = []

    async def send_text(chat_id: str, text: str) -> None:
        sent_text.append(text)

    async def send_card(chat_id: str, card: dict) -> None:
        sent_cards.append(card)

    with session_local() as session:
        _add_item(session, item_id=1, timeliness=80, value=90)
        session.commit()

        delivery = asyncio.run(
            deliver_quick_awareness_digest(
                session,
                user_id="ou_123",
                chat_id="oc_123",
                delivery_date=date(2026, 6, 2),
                send_text=send_text,
                send_card=send_card,
            )
        )

        assert delivery is not None
        assert sent_text == []
        assert len(sent_cards) == 1
        actions = [
            button["value"]
            for element in sent_cards[0]["elements"]
            if element["tag"] == "action"
            for button in element["actions"]
        ]
        assert actions == [
            {"action": "feedback_useful", "position": 1},
            {"action": "feedback_wrong_category", "position": 1},
            {"action": "feedback_too_long", "position": 1},
        ]


def test_digest_card_failure_falls_back_to_text() -> None:
    session_local = _session_local()
    sent_text = []

    async def send_text(chat_id: str, text: str) -> None:
        sent_text.append(text)

    async def send_card(chat_id: str, card: dict) -> None:
        raise RuntimeError("card unavailable")

    with session_local() as session:
        _add_item(session, item_id=1, timeliness=80, value=90)
        session.commit()

        delivery = asyncio.run(
            deliver_quick_awareness_digest(
                session,
                user_id="ou_123",
                chat_id="oc_123",
                delivery_date=date(2026, 6, 2),
                send_text=send_text,
                send_card=send_card,
            )
        )

        assert delivery is not None
        assert "昨天有 1 条" in sent_text[0]


def test_formal_digest_occurs_at_most_once_per_day() -> None:
    session_local = _session_local()

    async def send_text(chat_id: str, text: str) -> None:
        return None

    with session_local() as session:
        _add_item(session, item_id=1, timeliness=80, value=90)
        session.commit()

        for expected in (True, False):
            delivery = asyncio.run(
                deliver_quick_awareness_digest(
                    session,
                    user_id="ou_123",
                    chat_id="oc_123",
                    delivery_date=date(2026, 6, 2),
                    send_text=send_text,
                )
            )
            assert (delivery is not None) is expected

        assert len(session.scalars(select(Delivery)).all()) == 1


def test_digest_is_silent_for_empty_queue() -> None:
    session_local = _session_local()
    with session_local() as session:
        delivery = asyncio.run(
            deliver_quick_awareness_digest(
                session,
                user_id="ou_123",
                chat_id="oc_123",
                delivery_date=date(2026, 6, 2),
                send_text=lambda *_: None,
            )
        )

        assert delivery is None
