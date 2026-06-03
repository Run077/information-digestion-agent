from types import SimpleNamespace

import pytest

from app.channels.feishu import normalize_feishu_message
from app.channels.feishu import normalize_feishu_action


def test_normalize_feishu_message_accepts_direct_chat_id() -> None:
    incoming = normalize_feishu_message(
        SimpleNamespace(
            message_id="om_123",
            chat_id="oc_123",
            sender_id="ou_123",
            message_type="text",
            content_text="hello",
            raw={"source": "test"},
        )
    )

    assert incoming.external_message_id == "om_123"
    assert incoming.chat_id == "oc_123"
    assert incoming.text == "hello"


def test_normalize_feishu_message_accepts_conversation_chat_id() -> None:
    incoming = normalize_feishu_message(
        SimpleNamespace(
            message_id="om_123",
            conversation=SimpleNamespace(chat_id="oc_123"),
            content_text="hello",
        )
    )

    assert incoming.chat_id == "oc_123"


def test_normalize_feishu_message_rejects_missing_chat_id() -> None:
    with pytest.raises(ValueError, match="chat ID"):
        normalize_feishu_message(SimpleNamespace(message_id="om_123"))


def test_normalize_feishu_menu_action_reads_event_key() -> None:
    action = normalize_feishu_action(
        {
            "header": {"event_id": "evt_123"},
            "event": {
                "chat_id": "oc_123",
                "event_key": "start_learning",
                "operator": {"operator_id": {"open_id": "ou_123"}},
            },
        },
        action_source="menu",
    )

    assert action.external_event_id == "evt_123"
    assert action.chat_id == "oc_123"
    assert action.sender_id == "ou_123"
    assert action.action_source == "menu"
    assert action.action_key == "start_learning"


def test_normalize_feishu_typed_menu_action_reads_event_key() -> None:
    action = normalize_feishu_action(
        SimpleNamespace(
            header=SimpleNamespace(event_id="evt_typed"),
            event=SimpleNamespace(
                event_key="view_settings",
                operator=SimpleNamespace(
                    operator_id=SimpleNamespace(open_id="ou_123")
                ),
            ),
        ),
        action_source="menu",
    )

    assert action.external_event_id == "evt_typed"
    assert action.chat_id == ""
    assert action.sender_id == "ou_123"
    assert action.action_key == "view_settings"


def test_normalize_feishu_card_action_reads_button_value() -> None:
    action = normalize_feishu_action(
        {
            "header": {"event_id": "evt_card"},
            "event": {
                "context": {"open_chat_id": "oc_123"},
                "operator": {"open_id": "ou_123"},
                "action": {"value": {"action": "feedback_useful", "position": 2}},
            },
        },
        action_source="card",
    )

    assert action.external_event_id == "evt_card"
    assert action.chat_id == "oc_123"
    assert action.sender_id == "ou_123"
    assert action.action_key == "feedback_useful"
    assert action.value == {"action": "feedback_useful", "position": 2}
