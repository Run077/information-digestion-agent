from app.parsers.base import ContentParser, SourcePlatform
from app.parsers.wechat_article import WechatArticleParser
from app.parsers.xiaohongshu import XiaohongshuParser


class ParserRegistry:
    def __init__(self, parsers: list[ContentParser] | None = None) -> None:
        self.parsers = parsers or [WechatArticleParser(), XiaohongshuParser()]

    def find(self, platform: SourcePlatform) -> ContentParser | None:
        return next(
            (parser for parser in self.parsers if parser.supports(platform)), None
        )
