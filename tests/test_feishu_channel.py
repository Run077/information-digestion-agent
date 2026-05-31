from types import SimpleNamespace

import pytest

from app.channels.feishu import normalize_feishu_message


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
