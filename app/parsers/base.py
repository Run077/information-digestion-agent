from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Protocol


class SourcePlatform(StrEnum):
    WECHAT_ARTICLE = "wechat_article"
    XIAOHONGSHU = "xiaohongshu"
    UNSUPPORTED = "unsupported"


class SourceType(StrEnum):
    DIRECT = "direct"
    SECONDARY = "secondary"
    USER_SUPPLIED = "user_supplied"


@dataclass(frozen=True)
class ParseResult:
    parser_name: str
    parser_version: str
    source_platform: SourcePlatform
    source_type: SourceType
    original_url: str
    resolved_url: str
    title: str = ""
    author: str = ""
    published_at: str = ""
    source_text: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)
    error_code: str = ""
    error_message: str = ""

    @property
    def succeeded(self) -> bool:
        return not self.error_code


class ContentParser(Protocol):
    def supports(self, platform: SourcePlatform) -> bool: ...

    async def parse(self, url: str) -> ParseResult: ...
