import asyncio

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.brain.classifier import ContentClassifier
from app.brain.context import ClassificationContext
from app.governance.confidence import ConfidenceLevel
from app.models.audit import AuditEvent
from app.models.base import Base
from app.models.content import Content, ParseAttempt
from app.models.trace import TraceEvent
from app.orchestration.content_pipeline import ContentPipeline
from app.parsers.base import ParseResult, SourcePlatform, SourceType
from app.parsers.registry import ParserRegistry


class FakeParser:
    def supports(self, platform: SourcePlatform) -> bool:
        return platform == SourcePlatform.WECHAT_ARTICLE

    async def parse(self, url: str) -> ParseResult:
        return ParseResult(
            parser_name="fake",
            parser_version="0.1.0",
            source_platform=SourcePlatform.WECHAT_ARTICLE,
            source_type=SourceType.DIRECT,
            original_url=url,
            resolved_url=url,
            title="A complete tutorial",
            source_text="This tutorial explains a useful method. " * 40,
        )


class FailingProvider:
    name = "failing"
    version = "0.1.0"

    async def classify(self, context: ClassificationContext) -> None:
        raise RuntimeError("Provider unavailable")


def _session_local() -> sessionmaker:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)


def test_pipeline_routes_complete_article_to_deep_learning_candidate() -> None:
    pipeline = ContentPipeline(ParserRegistry([FakeParser()]))
    session_local = _session_local()

    with session_local() as session:
        outcome = asyncio.run(
            pipeline.process_text(
                session,
                user_id="ou_123",
                text="https://mp.weixin.qq.com/s/abc",
            )
        )

        assert outcome.handled is True
        assert outcome.confidence_level == ConfidenceLevel.A
        assert outcome.queue_type == "deep_learning"
        assert len(session.scalars(select(Content)).all()) == 1
        assert len(session.scalars(select(ParseAttempt)).all()) == 1
        traces = session.scalars(select(TraceEvent)).all()
        audits = session.scalars(select(AuditEvent)).all()
        assert {trace.event_type for trace in traces} == {
            "classification_accepted",
            "content_routed",
            "learning_questions_ready",
        }
        assert {audit.action for audit in audits} == {
            "classification_accepted",
            "content_accepted",
            "learning_questions_ready",
        }


def test_pipeline_does_not_store_duplicate_url_twice() -> None:
    pipeline = ContentPipeline(ParserRegistry([FakeParser()]))
    session_local = _session_local()

    with session_local() as session:
        asyncio.run(
            pipeline.process_text(
                session, user_id="ou_123", text="https://mp.weixin.qq.com/s/abc"
            )
        )
        duplicate = asyncio.run(
            pipeline.process_text(
                session, user_id="ou_123", text="https://mp.weixin.qq.com/s/abc"
            )
        )

        assert "之前已经收过" in duplicate.reply
        assert len(session.scalars(select(Content)).all()) == 1


def test_pipeline_archives_unsupported_platform() -> None:
    pipeline = ContentPipeline(ParserRegistry([]))
    session_local = _session_local()

    with session_local() as session:
        outcome = asyncio.run(
            pipeline.process_text(
                session, user_id="ou_123", text="https://example.com/article"
            )
        )

        assert outcome.confidence_level == ConfidenceLevel.D
        assert outcome.queue_type == "low_value_archive"
        assert "先支持小红书和微信公众号" in outcome.reply


def test_pipeline_keeps_conservative_queue_when_provider_fails() -> None:
    pipeline = ContentPipeline(
        ParserRegistry([FakeParser()]),
        classifier=ContentClassifier(FailingProvider()),
    )
    session_local = _session_local()

    with session_local() as session:
        outcome = asyncio.run(
            pipeline.process_text(
                session,
                user_id="ou_123",
                text="https://mp.weixin.qq.com/s/provider-failure",
            )
        )

        assert outcome.queue_type == "deep_learning_candidate"
        trace = session.scalar(
            select(TraceEvent).where(
                TraceEvent.event_type == "classification_fallback"
            )
        )
        assert trace is not None
        assert "Provider unavailable" in trace.output_summary
