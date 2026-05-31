from app.parsers.base import ParseResult, SourcePlatform, SourceType
from app.parsers.html_fetcher import HttpHtmlFetcher
from app.parsers.html_tools import extract_public_html


class XiaohongshuParser:
    name = "xiaohongshu"
    version = "0.1.0"

    def __init__(self, fetcher: HttpHtmlFetcher | None = None) -> None:
        self.fetcher = fetcher or HttpHtmlFetcher()

    def supports(self, platform: SourcePlatform) -> bool:
        return platform == SourcePlatform.XIAOHONGSHU

    async def parse(self, url: str) -> ParseResult:
        try:
            fetched = await self.fetcher.fetch(url)
        except Exception as exc:
            return self._error(url, url, "fetch_failed", str(exc))

        html = extract_public_html(fetched.text)
        title = html.metadata("og:title") or html.title
        source_text = html.metadata("og:description") or html.metadata("description")
        if not source_text:
            return self._error(
                url,
                fetched.resolved_url,
                "content_text_missing",
                "Xiaohongshu public page did not expose reusable text.",
                title=title,
            )
        return ParseResult(
            parser_name=self.name,
            parser_version=self.version,
            source_platform=SourcePlatform.XIAOHONGSHU,
            source_type=SourceType.SECONDARY,
            original_url=url,
            resolved_url=fetched.resolved_url,
            title=title,
            source_text=source_text,
        )

    def _error(
        self, url: str, resolved_url: str, code: str, message: str, title: str = ""
    ) -> ParseResult:
        return ParseResult(
            parser_name=self.name,
            parser_version=self.version,
            source_platform=SourcePlatform.XIAOHONGSHU,
            source_type=SourceType.SECONDARY,
            original_url=url,
            resolved_url=resolved_url,
            title=title,
            error_code=code,
            error_message=message,
        )
