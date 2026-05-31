from app.governance.confidence import ConfidenceLevel, assign_confidence
from app.parsers.base import ParseResult, SourcePlatform, SourceType


def _result(**overrides: str) -> ParseResult:
    values = {
        "parser_name": "test",
        "parser_version": "0.1.0",
        "source_platform": SourcePlatform.WECHAT_ARTICLE,
        "source_type": SourceType.DIRECT,
        "original_url": "https://example.com",
        "resolved_url": "https://example.com",
    }
    values.update(overrides)
    return ParseResult(**values)


def test_assigns_a_when_substantial_source_text_is_available() -> None:
    level, _ = assign_confidence(_result(source_text="a" * 500))

    assert level == ConfidenceLevel.A


def test_assigns_c_when_only_title_survives_parse_failure() -> None:
    level, _ = assign_confidence(
        _result(title="Visible title", error_code="content_text_missing")
    )

    assert level == ConfidenceLevel.C
