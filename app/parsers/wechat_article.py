from app.parsers.base import ParseResult, SourcePlatform, SourceType
from app.parsers.html_fetcher import HttpHtmlFetcher
from app.parsers.html_tools import extract_public_html


class WechatArticleParser:
    name = "wechat_article"
    version = "0.1.0"

    def __init__(self, fetcher: HttpHtmlFetcher | None = None) -> None:
        self.fetcher = fetcher or HttpHtmlFetcher()

    def supports(self, platform: SourcePlatform) -> bool:
        return platform == SourcePlatform.WECHAT_ARTICLE

    async def parse(self, url: str) -> ParseResult:
        try:
            fetched = await self.fetcher.fetch(url)
        except Exception as exc:
            return self._error(url, url, "fetch_failed", str(exc))

        html = extract_public_html(fetched.text)
        title = html.text_by_id("activity-name") or html.title
        author = html.text_by_id("js_name")
        published_at = html.text_by_id("publish_time")
        if not html.has_id("js_content"):
            return self._error(
                url,
                fetched.resolved_url,
                "article_body_missing",
                "WeChat article body was not present in the public HTML.",
                title=title,
            )
        return ParseResult(
            parser_name=self.name,
            parser_version=self.version,
            source_platform=SourcePlatform.WECHAT_ARTICLE,
            source_type=SourceType.DIRECT,
            original_url=url,
            resolved_url=fetched.resolved_url,
            title=title,
            author=author,
            published_at=published_at,
            source_text=html.text_by_id("js_content"),
        )

    def _error(
        self, url: str, resolved_url: str, code: str, message: str, title: str = ""
    ) -> ParseResult:
        return ParseResult(
            parser_name=self.name,
            parser_version=self.version,
            source_platform=SourcePlatform.WECHAT_ARTICLE,
            source_type=SourceType.DIRECT,
            original_url=url,
            resolved_url=resolved_url,
            title=title,
            error_code=code,
            error_message=message,
        )
