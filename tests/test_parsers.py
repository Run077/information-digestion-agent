import asyncio

from app.parsers.html_fetcher import FetchResult
from app.parsers.wechat_article import WechatArticleParser
from app.parsers.xiaohongshu import XiaohongshuParser


class FakeFetcher:
    def __init__(self, html: str) -> None:
        self.html = html

    async def fetch(self, url: str) -> FetchResult:
        return FetchResult(requested_url=url, resolved_url=url, text=self.html)


def test_wechat_article_parser_extracts_public_article() -> None:
    parser = WechatArticleParser(
        FakeFetcher(
            """
            <h1 id="activity-name">Harness Engineering</h1>
            <span id="js_name">Datawhale</span>
            <em id="publish_time">2026-05-31</em>
            <div id="js_content"><p>Agent Harness is a system.</p></div>
            """
        )
    )

    result = asyncio.run(parser.parse("https://mp.weixin.qq.com/s/abc"))

    assert result.succeeded is True
    assert result.title == "Harness Engineering"
    assert result.author == "Datawhale"
    assert result.source_text == "Agent Harness is a system."


def test_xiaohongshu_parser_reports_metadata_only_page() -> None:
    parser = XiaohongshuParser(
        FakeFetcher('<meta property="og:title" content="周末去哪玩">')
    )

    result = asyncio.run(parser.parse("https://www.xiaohongshu.com/explore/123"))

    assert result.succeeded is False
    assert result.title == "周末去哪玩"
    assert result.error_code == "content_text_missing"
