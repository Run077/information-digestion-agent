import logging
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

from app.channels.base import IncomingAction, IncomingMessage
from app.settings import Settings

logger = logging.getLogger(__name__)

MessageHandler = Callable[[IncomingMessage], Awaitable[None]]
ActionHandler = Callable[[IncomingAction], Awaitable[None]]


class FeishuChannelAdapter:
    def __init__(
        self,
        settings: Settings,
        on_message: MessageHandler,
        on_action: ActionHandler | None = None,
    ) -> None:
        self._settings = settings
        self._on_message = on_message
        self._on_action = on_action
        self._channel = None

    def _build_channel(self):
        try:
            from lark_oapi.channel import FeishuChannel
        except ImportError as error:
            raise RuntimeError(
                "lark-oapi is not installed. Install project dependencies first."
            ) from error

        channel = FeishuChannel(
            app_id=self._settings.feishu_app_id,
            app_secret=self._settings.feishu_app_secret,
        )

        async def handle_message(message) -> None:
            incoming = normalize_feishu_message(message)
            await self._on_message(incoming)

        async def handle_menu(event) -> None:
            if not self._on_action:
                return
            incoming = normalize_feishu_action(event, action_source="menu")
            await self._on_action(incoming)

        async def handle_card(event) -> None:
            if not self._on_action:
                return
            incoming = normalize_feishu_action(event, action_source="card")
            await self._on_action(incoming)

        channel.on("message", handle_message)
        channel.on("cardAction", handle_card)
        _register_bot_menu_processor(channel, handle_menu)
        return channel

    async def connect(self) -> None:
        if self._channel is None:
            self._channel = self._build_channel()
        logger.info("Connecting Feishu channel")
        await self._channel.connect()

    def run_forever(self) -> None:
        if self._channel is None:
            self._channel = self._build_channel()
        logger.info("Starting Feishu channel")
        self._channel.start()

    async def send_text(self, chat_id: str, text: str) -> None:
        if self._channel is None:
            self._channel = self._build_channel()
        await self._channel.send(chat_id, {"text": text})

    async def send_card(self, chat_id: str, card: dict) -> None:
        if self._channel is None:
            self._channel = self._build_channel()
        await self._channel.send(chat_id, {"card": card})


def normalize_feishu_message(message) -> IncomingMessage:
    conversation = getattr(message, "conversation", None)
    chat_id = getattr(message, "chat_id", "") or getattr(conversation, "chat_id", "")
    if not chat_id:
        raise ValueError("Feishu message did not include a chat ID")

    message_id = getattr(message, "message_id", "")
    if not message_id:
        raise ValueError("Feishu message did not include a message ID")

    return IncomingMessage(
        channel="feishu",
        external_message_id=message_id,
        chat_id=chat_id,
        sender_id=getattr(message, "sender_id", ""),
        message_type=getattr(message, "message_type", "text"),
        text=getattr(message, "content_text", ""),
        raw_payload=getattr(message, "raw", {}) or {},
    )


def normalize_feishu_action(event, *, action_source: str) -> IncomingAction:
    raw = _raw_payload(event)
    body = _event_body(raw)

    external_event_id = (
        _first_text(
            _get(raw, ("header", "event_id")),
            _get(raw, ("event_id",)),
            getattr(event, "event_id", ""),
            getattr(event, "message_id", ""),
        )
        or f"{action_source}:{uuid.uuid4().hex}"
    )
    chat_id = _first_text(
        _get(body, ("chat_id",)),
        _get(body, ("open_chat_id",)),
        _get(body, ("context", "open_chat_id")),
        _get(body, ("operator", "chat_id")),
        getattr(event, "chat_id", ""),
    )

    sender_id = _first_text(
        _get(body, ("operator", "operator_id", "open_id")),
        _get(body, ("operator", "open_id")),
        _get(body, ("operator", "user_id", "open_id")),
        _get(body, ("user", "open_id")),
        _get(body, ("open_id",)),
        getattr(event, "sender_id", ""),
    )

    value = _action_value(body) or _action_value(raw) or {}
    action_key = _first_text(
        value.get("action") if isinstance(value, dict) else "",
        value.get("action_key") if isinstance(value, dict) else "",
        _action_key(body),
        _action_key(raw),
    )
    if not action_key:
        raise ValueError("Feishu action did not include an action key")

    return IncomingAction(
        channel="feishu",
        external_event_id=external_event_id,
        chat_id=chat_id,
        sender_id=sender_id,
        action_source=action_source,
        action_key=action_key,
        value=value if isinstance(value, dict) else {},
        raw_payload=raw,
    )


def _raw_payload(event) -> dict:
    if isinstance(event, dict):
        return event
    raw = getattr(event, "raw", None)
    if isinstance(raw, dict):
        return raw
    data = getattr(event, "data", None)
    if isinstance(data, dict):
        return data
    try:
        from lark_oapi.channel._coerce import obj_to_dict

        converted = obj_to_dict(event)
        if isinstance(converted, dict):
            return converted
    except Exception:
        return {}
    return {}


def _event_body(raw: dict) -> dict:
    event = raw.get("event", raw)
    return event if isinstance(event, dict) else raw


def _get(payload: dict, path: tuple[str, ...]) -> Any:
    current: Any = payload
    for key in path:
        if isinstance(current, dict):
            current = current.get(key, "")
        else:
            current = getattr(current, key, "")
    return current


def _first_text(*values: Any) -> str:
    for value in values:
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _action_value(payload: dict) -> dict:
    value = _get(payload, ("action", "value"))
    return value if isinstance(value, dict) else {}


def _action_key(payload: dict) -> str:
    return _first_text(
        _get(payload, ("event_key",)),
        _get(payload, ("action", "value", "action")),
        _get(payload, ("action", "value", "action_key")),
        _get(payload, ("action_key",)),
    )


def _register_bot_menu_processor(channel, handler: Callable[[Any], Awaitable[None]]) -> None:
    original_build_dispatcher = channel._build_dispatcher

    def build_dispatcher_with_bot_menu():
        dispatcher = original_build_dispatcher()
        try:
            from lark_oapi.api.application.v6.processor import (
                P2ApplicationBotMenuV6Processor,
            )

            dispatcher._processorMap["p2.application.bot.menu_v6"] = (
                P2ApplicationBotMenuV6Processor(lambda data: channel.schedule(handler(data)))
            )
        except Exception:
            logger.exception("Failed to register Feishu bot menu processor")
        return dispatcher

    channel._build_dispatcher = build_dispatcher_with_bot_menu
