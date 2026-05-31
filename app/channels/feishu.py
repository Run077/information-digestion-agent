import logging
from collections.abc import Awaitable, Callable

from app.channels.base import IncomingMessage
from app.settings import Settings

logger = logging.getLogger(__name__)

MessageHandler = Callable[[IncomingMessage], Awaitable[None]]


class FeishuChannelAdapter:
    def __init__(self, settings: Settings, on_message: MessageHandler) -> None:
        self._settings = settings
        self._on_message = on_message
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

        channel.on("message", handle_message)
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
