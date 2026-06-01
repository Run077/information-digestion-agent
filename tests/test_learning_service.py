import asyncio

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.brain.question_schema import LearningQuestionCandidate
from app.models.base import Base
from app.models.content import Content
from app.models.learning import LearningQuestion
from app.models.trace import TraceEvent
from app.services.learning_service import (
    LearningQuestionService,
    preview_latest_learning_questions,
)


def _session_local() -> sessionmaker:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)


def _content() -> Content:
    source_text = "\n".join(
        [
            "第一段用于解释 Harness 的执行环境与工具边界，这里包含足够长的测试文本。",
            "第二段用于解释上下文管理与生命周期编排，这里同样包含足够长的测试文本。",
            "第三段用于解释可观测性、验证和治理闭环，这里仍然包含足够长的测试文本。",
        ]
    )
    return Content(
        user_id="ou_123",
        original_url="https://mp.weixin.qq.com/s/abc",
        normalized_url="https://mp.weixin.qq.com/s/abc",
        source_platform="wechat_article",
        source_type="direct",
        title="Harness 教程",
        source_text=source_text,
        confidence_level="A",
        confidence_reason="Full source recovered.",
        queue_type="deep_learning",
    )


def test_service_stores_three_verified_questions_and_previews_them() -> None:
    session_local = _session_local()
    with session_local() as session:
        content = _content()
        session.add(content)
        session.flush()

        result = asyncio.run(
            LearningQuestionService().generate_for_content(session, content)
        )
        session.commit()

        assert result.succeeded is True
        assert result.question_count == 3
        assert len(session.scalars(select(LearningQuestion)).all()) == 3
        preview = preview_latest_learning_questions(session, "ou_123")
        assert "深度学习题库" in preview
        assert "《Harness 教程》" in preview
        assert "共 3 题" in preview
        assert "第 1 题" in preview
        assert "【参考答案】" in preview
        assert "【原文依据】" in preview
        assert "出处：" not in preview


class FabricatingGenerator:
    name = "fabricating"
    version = "0.1.0"

    async def generate(self, content: Content) -> list[LearningQuestionCandidate]:
        return [
            LearningQuestionCandidate(
                question="问题",
                answer="答案",
                citation_text="原文不存在的引用",
                citation_start=0,
                citation_end=8,
            )
            for _ in range(3)
        ]


def test_service_discards_fabricated_citations_without_partial_storage() -> None:
    session_local = _session_local()
    with session_local() as session:
        content = _content()
        session.add(content)
        session.flush()

        result = asyncio.run(
            LearningQuestionService(FabricatingGenerator()).generate_for_content(
                session, content
            )
        )
        session.commit()

        assert result.succeeded is False
        assert len(session.scalars(select(LearningQuestion)).all()) == 0
        trace_types = {
            trace.event_type for trace in session.scalars(select(TraceEvent)).all()
        }
        assert "learning_question_rejected" in trace_types
        assert "learning_questions_fallback" in trace_types


class FailingGenerator:
    name = "failing"
    version = "0.1.0"

    async def generate(self, content: Content) -> list[LearningQuestionCandidate]:
        raise RuntimeError("Generator unavailable")


def test_generator_failure_preserves_content_and_traces_fallback() -> None:
    session_local = _session_local()
    with session_local() as session:
        content = _content()
        session.add(content)
        session.flush()

        result = asyncio.run(
            LearningQuestionService(FailingGenerator()).generate_for_content(
                session, content
            )
        )
        session.commit()

        assert result.succeeded is False
        assert session.get(Content, content.id) is not None
        trace = session.scalar(
            select(TraceEvent).where(
                TraceEvent.event_type == "learning_questions_fallback"
            )
        )
        assert trace is not None
        assert "Generator unavailable" in trace.output_summary
