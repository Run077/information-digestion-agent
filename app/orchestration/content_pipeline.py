from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.brain.classifier import ContentClassifier
from app.brain.provider import MockBrainProvider
from app.governance.confidence import ConfidenceLevel, assign_confidence
from app.models.content import Content, ParseAttempt
from app.parsers.base import ParseResult, SourcePlatform, SourceType
from app.parsers.registry import ParserRegistry
from app.parsers.url_tools import detect_platform, extract_first_url, normalize_url
from app.services.telemetry import record_audit, record_trace
from app.services.learning_service import LearningQuestionService

QUEUE_BY_CONFIDENCE = {
    ConfidenceLevel.A: "deep_learning_candidate",
    ConfidenceLevel.B: "quick_awareness",
    ConfidenceLevel.C: "pending_completion",
    ConfidenceLevel.D: "low_value_archive",
}


@dataclass(frozen=True)
class PipelineOutcome:
    handled: bool
    reply: str = ""
    content_id: int | None = None
    confidence_level: ConfidenceLevel | None = None
    queue_type: str = ""


class ContentPipeline:
    def __init__(
        self,
        registry: ParserRegistry | None = None,
        classifier: ContentClassifier | None = None,
        learning_service: LearningQuestionService | None = None,
    ) -> None:
        self.registry = registry or ParserRegistry()
        self.classifier = classifier or ContentClassifier(MockBrainProvider())
        self.learning_service = learning_service or LearningQuestionService()

    async def process_text(
        self, session: Session, *, user_id: str, text: str
    ) -> PipelineOutcome:
        url = extract_first_url(text)
        if not url:
            return PipelineOutcome(handled=False)

        normalized_url = normalize_url(url)
        duplicate = session.scalar(
            select(Content).where(
                Content.user_id == user_id,
                Content.normalized_url == normalized_url,
            )
        )
        if duplicate:
            return PipelineOutcome(
                handled=True,
                reply="这条内容之前已经收过了，我不会重复加入队列。",
                content_id=duplicate.id,
                confidence_level=ConfidenceLevel(duplicate.confidence_level),
                queue_type=duplicate.queue_type,
            )

        platform = detect_platform(normalized_url)
        parser = self.registry.find(platform)
        result = (
            await parser.parse(normalized_url)
            if parser
            else _unsupported_result(normalized_url)
        )
        confidence, reason = assign_confidence(result)
        queue_type = QUEUE_BY_CONFIDENCE[confidence]
        content = Content(
            user_id=user_id,
            original_url=url,
            normalized_url=normalized_url,
            source_platform=platform.value,
            source_type=result.source_type.value,
            title=result.title,
            author=result.author,
            published_at=result.published_at,
            source_text=result.source_text,
            confidence_level=confidence.value,
            confidence_reason=reason,
            queue_type=queue_type,
            metadata_json=result.metadata,
        )
        session.add(content)
        try:
            session.flush()
        except IntegrityError:
            session.rollback()
            return PipelineOutcome(
                handled=True,
                reply="这条内容之前已经收过了，我不会重复加入队列。",
            )

        session.add(
            ParseAttempt(
                content_id=content.id,
                parser_name=result.parser_name,
                parser_version=result.parser_version,
                resolved_url=result.resolved_url,
                succeeded=result.succeeded,
                error_code=result.error_code,
                error_message=result.error_message,
            )
        )
        classification = None
        if confidence in {ConfidenceLevel.A, ConfidenceLevel.B}:
            classification = await self.classifier.classify(content)
            record_trace(
                session,
                stage="agent_brain",
                event_type=(
                    "classification_accepted"
                    if classification.succeeded
                    else "classification_fallback"
                ),
                input_summary=f"{content.title}\n{content.source_text[:500]}",
                output_summary=(
                    f"{content.content_type}:{content.queue_type}:"
                    f"{content.value_score}:{content.timeliness_score}"
                    if classification.succeeded
                    else classification.error
                ),
                metadata={
                    "content_id": content.id,
                    "provider": classification.provider_name,
                    "provider_version": classification.provider_version,
                },
            )
            record_audit(
                session,
                actor="system",
                action=(
                    "classification_accepted"
                    if classification.succeeded
                    else "classification_fallback"
                ),
                entity_type="content",
                entity_id=str(content.id),
                reason=(
                    content.classification_reason
                    if classification.succeeded
                    else classification.error
                ),
                metadata={
                    "provider": classification.provider_name,
                    "provider_version": classification.provider_version,
                    "queue_type": content.queue_type,
                },
            )
            if classification.succeeded and content.queue_type == "deep_learning":
                await self.learning_service.generate_for_content(session, content)
        record_trace(
            session,
            stage="orchestration",
            event_type="content_routed",
            input_summary=normalized_url,
            output_summary=f"{platform.value}:{confidence.value}:{content.queue_type}",
            metadata={
                "content_id": content.id,
                "parser": result.parser_name,
                "parse_succeeded": result.succeeded,
                "error_code": result.error_code,
            },
        )
        record_audit(
            session,
            actor=user_id,
            action="content_accepted",
            entity_type="content",
            entity_id=str(content.id),
            reason=reason,
            metadata={
                "source_platform": platform.value,
                "confidence_level": confidence.value,
                "queue_type": content.queue_type,
            },
        )
        session.commit()
        return PipelineOutcome(
            handled=True,
            reply=_reply_for(platform, confidence, content.queue_type),
            content_id=content.id,
            confidence_level=confidence,
            queue_type=content.queue_type,
        )


def _unsupported_result(url: str) -> ParseResult:
    return ParseResult(
        parser_name="unsupported",
        parser_version="0.1.0",
        source_platform=SourcePlatform.UNSUPPORTED,
        source_type=SourceType.SECONDARY,
        original_url=url,
        resolved_url=url,
        error_code="unsupported_platform",
        error_message="The source platform is not supported in V0.1.",
    )


def _reply_for(
    platform: SourcePlatform, confidence: ConfidenceLevel, queue_type: str
) -> str:
    if platform == SourcePlatform.UNSUPPORTED:
        return (
            "已收下链接。目前 V0.1 先支持小红书和微信公众号内容解析，"
            "我会先保存这条链接。"
        )
    if confidence == ConfidenceLevel.A:
        return f"已收下。内容已完整解析，并已进入 {_queue_label(queue_type)}。"
    if confidence == ConfidenceLevel.B:
        return "已收下。内容只读取到部分信息，我会谨慎处理。"
    if confidence == ConfidenceLevel.C:
        return "这条内容暂时无法完整读取。你可以补充截图或复制正文；否则我会先保存链接。"
    return "已收下链接。暂时没有读取到可用内容，我会先放入归档。"


def _queue_label(queue_type: str) -> str:
    return {
        "deep_learning": "深度学习队列",
        "deep_learning_candidate": "深度学习候选队列",
        "quick_awareness": "快速知晓队列",
        "low_value_archive": "低价值归档",
        "pending_completion": "待补充队列",
    }.get(queue_type, "待处理队列")
