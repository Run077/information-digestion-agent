from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.brain.question_generator import MockQuestionGenerator, QuestionGenerator
from app.governance.question_verifier import (
    QuestionRejected,
    verify_question_candidate,
    verify_question_generation_allowed,
)
from app.models.content import Content
from app.models.learning import LearningQuestion
from app.services.telemetry import record_audit, record_trace


@dataclass(frozen=True)
class QuestionGenerationResult:
    succeeded: bool
    question_count: int
    error: str = ""


class LearningQuestionService:
    def __init__(self, generator: QuestionGenerator | None = None) -> None:
        self.generator = generator or MockQuestionGenerator()

    async def generate_for_content(
        self, session: Session, content: Content
    ) -> QuestionGenerationResult:
        existing = session.scalars(
            select(LearningQuestion).where(LearningQuestion.content_id == content.id)
        ).all()
        if existing:
            return QuestionGenerationResult(succeeded=True, question_count=len(existing))

        try:
            verify_question_generation_allowed(content)
            candidates = await self.generator.generate(content)
        except Exception as exc:
            return self._fallback(session, content, str(exc))

        verified = []
        for candidate in candidates[:5]:
            try:
                verify_question_candidate(candidate, content.source_text)
            except QuestionRejected as exc:
                record_trace(
                    session,
                    stage="verification",
                    event_type="learning_question_rejected",
                    output_summary=str(exc),
                    metadata={"content_id": content.id},
                )
                continue
            verified.append(candidate)

        if len(verified) < 3:
            return self._fallback(
                session,
                content,
                f"Only {len(verified)} verified learning questions survived.",
            )

        for position, candidate in enumerate(verified, start=1):
            session.add(
                LearningQuestion(
                    content_id=content.id,
                    position=position,
                    question=candidate.question,
                    answer=candidate.answer,
                    citation_text=candidate.citation_text,
                    citation_start=candidate.citation_start,
                    citation_end=candidate.citation_end,
                    verification_status="verified",
                )
            )
        record_trace(
            session,
            stage="agent_brain",
            event_type="learning_questions_ready",
            output_summary=f"{len(verified)} verified questions",
            metadata={
                "content_id": content.id,
                "generator": self.generator.name,
                "generator_version": self.generator.version,
            },
        )
        record_audit(
            session,
            actor="system",
            action="learning_questions_ready",
            entity_type="content",
            entity_id=str(content.id),
            reason=f"{len(verified)} verified questions stored.",
            metadata={
                "generator": self.generator.name,
                "generator_version": self.generator.version,
            },
        )
        return QuestionGenerationResult(succeeded=True, question_count=len(verified))

    def _fallback(
        self, session: Session, content: Content, error: str
    ) -> QuestionGenerationResult:
        record_trace(
            session,
            stage="agent_brain",
            event_type="learning_questions_fallback",
            output_summary=error,
            metadata={
                "content_id": content.id,
                "generator": self.generator.name,
                "generator_version": self.generator.version,
            },
        )
        record_audit(
            session,
            actor="system",
            action="learning_questions_fallback",
            entity_type="content",
            entity_id=str(content.id),
            reason=error,
            metadata={
                "generator": self.generator.name,
                "generator_version": self.generator.version,
            },
        )
        return QuestionGenerationResult(succeeded=False, question_count=0, error=error)


def preview_latest_learning_questions(session: Session, user_id: str) -> str:
    content = session.scalar(
        select(Content)
        .join(LearningQuestion, LearningQuestion.content_id == Content.id)
        .where(
            Content.user_id == user_id,
            LearningQuestion.verification_status == "verified",
        )
        .order_by(Content.id.desc())
        .limit(1)
    )
    if not content:
        return "目前还没有准备好的学习题。先分享一篇可完整读取的教程或方法类文章吧。"

    questions = session.scalars(
        select(LearningQuestion)
        .where(
            LearningQuestion.content_id == content.id,
            LearningQuestion.verification_status == "verified",
        )
        .order_by(LearningQuestion.position)
    ).all()
    if len(questions) < 3:
        return "目前还没有准备好的学习题。"

    parts = [
        "深度学习题库",
        f"《{content.title or '未命名内容'}》",
        f"共 {len(questions)} 题",
    ]
    for item in questions:
        parts.extend(
            [
                "",
                "──────────",
                f"第 {item.position} 题",
                item.question,
                "",
                "【参考答案】",
                item.answer,
                "",
                "【原文依据】",
                f"“{_short_evidence(item.citation_text)}”",
            ]
        )
    return "\n".join(parts)


def _short_evidence(citation_text: str, *, limit: int = 180) -> str:
    compact = " ".join(citation_text.split())
    return compact if len(compact) <= limit else f"{compact[:limit]}……"
