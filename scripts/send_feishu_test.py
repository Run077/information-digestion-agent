import asyncio

from app.channels.feishu import FeishuChannelAdapter
from app.settings import get_settings


async def unused_handler(_) -> None:
    return None


async def main() -> None:
    settings = get_settings()
    if not settings.feishu_test_chat_id:
        raise ValueError("Set FEISHU_TEST_CHAT_ID in .env before sending a test message")
    channel = FeishuChannelAdapter(settings, unused_handler)
    await channel.send_text(settings.feishu_test_chat_id, "信息消化 Agent 主动推送测试成功。")


if __name__ == "__main__":
    asyncio.run(main())
