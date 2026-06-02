from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.models.audit import AuditEvent
from app.models.base import Base
from app.models.content import Content
from app.models.learning import LearningQuestion, LearningSession
from app.models.trace import TraceEvent
from app.services.learning_session_service import (
    advance_session,
    end_session,
    reveal_current_answer,
    skip_session,
    start_or_resume_session,
)


def _session_local() -> sessionmaker:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)


def _add_content(session) -> Content:
    content = Content(
        user_id="ou_123",
        original_url="https://mp.weixin.qq.com/s/abc",
        normalized_url="https://mp.weixin.qq.com/s/abc",
        source_platform="wechat_article",
        source_type="direct",
        title="Harness 教程",
        source_text="完整正文",
        confidence_level="A",
        confidence_reason="Full source recovered.",
        queue_type="deep_learning",
    )
    session.add(content)
    session.flush()
    for position in range(1, 4):
        session.add(
            LearningQuestion(
                content_id=content.id,
                position=position,
                question=f"问题 {position}",
                answer=f"答案 {position}",
                citation_text=f"依据 {position}",
                citation_start=0,
                citation_end=1,
                verification_status="verified",
            )
        )
    session.commit()
    return content


def test_stepwise_session_requires_answer_before_next_question() -> None:
    session_local = _session_local()
    with session_local() as session:
        _add_content(session)

        started = start_or_resume_session(session, "ou_123")
        blocked = advance_session(session, "ou_123")
        answer = reveal_current_answer(session, "ou_123")
        next_question = advance_session(session, "ou_123")

        assert "第 1/3 题" in started.text
        assert "请先发送“查看答案”" in blocked.text
        assert "【参考答案】" in answer.text
        assert "第 2/3 题" in next_question.text


def test_session_completes_after_last_revealed_answer() -> None:
    session_local = _session_local()
    with session_local() as session:
        _add_content(session)
        start_or_resume_session(session, "ou_123")
        for _ in range(3):
            reveal_current_answer(session, "ou_123")
            reply = advance_session(session, "ou_123")

        learning_session = session.scalar(select(LearningSession))
        assert "已经完成" in reply.text
        assert learning_session.status == "completed"
        trace_types = {
            trace.event_type for trace in session.scalars(select(TraceEvent)).all()
        }
        audit_types = {
            audit.action for audit in session.scalars(select(AuditEvent)).all()
        }
        assert "learning_session_completed" in trace_types
        assert "learning_session_completed" in audit_types


def test_session_can_be_ended_or_skipped() -> None:
    session_local = _session_local()
    with session_local() as session:
        _add_content(session)
        start_or_resume_session(session, "ou_123")
        assert "进度已经保存" in end_session(session, "ou_123").text

        start_or_resume_session(session, "ou_123")
        assert "今晚已跳过" in skip_session(session, "ou_123").text

        statuses = session.scalars(
            select(LearningSession.status).order_by(LearningSession.id)
        ).all()
        assert statuses == ["ended", "skipped"]
