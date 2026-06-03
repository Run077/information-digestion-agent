from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class IncomingMessage:
    channel: str
    external_message_id: str
    chat_id: str
    sender_id: str
    message_type: str
    text: str
    raw_payload: dict = field(default_factory=dict)


@dataclass(frozen=True)
class IncomingAction:
    channel: str
    external_event_id: str
    chat_id: str
    sender_id: str
    action_source: str
    action_key: str
    value: dict = field(default_factory=dict)
    raw_payload: dict = field(default_factory=dict)


class ChannelAdapter(Protocol):
    async def send_text(self, chat_id: str, text: str) -> None: ...
