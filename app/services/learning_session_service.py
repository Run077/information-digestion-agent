from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.base import utc_now
from app.models.content import Content
from app.models.learning import LearningQuestion, LearningSession
from app.services.learning_service import _short_evidence
from app.services.telemetry import record_audit, record_trace


@dataclass(frozen=True)
class SessionReply:
    text: str
    session_id: int | None = None


def start_or_resume_session(session: Session, user_id: str) -> SessionReply:
    active = _active_session(session, user_id)
    if active:
        return SessionReply(_format_question(session, active), active.id)

    content = session.scalar(
        select(Content)
        .join(LearningQuestion, LearningQuestion.content_id == Content.id)
        .where(
            Content.user_id == user_id,
            Content.queue_type == "deep_learning",
            LearningQuestion.verification_status == "verified",
        )
        .group_by(Content.id)
        .having(func.count(LearningQuestion.id) >= 3)
        .order_by(Content.id.desc())
        .limit(1)
    )
    if not content:
        return SessionReply("目前还没有准备好的深度学习内容。")

    learning_session = LearningSession(
        user_id=user_id,
        content_id=content.id,
        status="active",
        current_position=1,
        answer_revealed=False,
    )
    session.add(learning_session)
    session.flush()
    _record_event(session, learning_session, "learning_session_started")
    session.commit()
    return SessionReply(_format_question(session, learning_session), learning_session.id)


def start_session_for_content(
    session: Session, user_id: str, content_id: int
) -> SessionReply:
    active = _active_session(session, user_id)
    if active:
        return SessionReply(_format_question(session, active), active.id)
    if _question_count(session, content_id) < 3:
        return SessionReply("当前内容没有足够的已验证学习题。")

    learning_session = LearningSession(
        user_id=user_id,
        content_id=content_id,
        status="active",
        current_position=1,
        answer_revealed=False,
    )
    session.add(learning_session)
    session.flush()
    _record_event(session, learning_session, "learning_session_started")
    session.commit()
    return SessionReply(_format_question(session, learning_session), learning_session.id)


def reveal_current_answer(session: Session, user_id: str) -> SessionReply:
    learning_session = _active_session(session, user_id)
    if not learning_session:
        return SessionReply("当前没有进行中的学习。发送“开始学习”即可开始。")

    question = _current_question(session, learning_session)
    if not question:
        return SessionReply("当前题目不存在，请发送“结束学习”后重新开始。")

    learning_session.answer_revealed = True
    _record_event(session, learning_session, "learning_answer_revealed")
    session.commit()
    return SessionReply(
        "\n".join(
            [
                f"第 {question.position} 题参考答案",
                "",
                "【参考答案】",
                question.answer,
                "",
                "【原文依据】",
                f"“{_short_evidence(question.citation_text)}”",
                "",
                "发送“下一题”继续，或发送“结束学习”。",
            ]
        ),
        learning_session.id,
    )


def advance_session(session: Session, user_id: str) -> SessionReply:
    learning_session = _active_session(session, user_id)
    if not learning_session:
        return SessionReply("当前没有进行中的学习。发送“开始学习”即可开始。")
    if not learning_session.answer_revealed:
        return SessionReply("请先发送“查看答案”，再进入下一题。", learning_session.id)

    total = _question_count(session, learning_session.content_id)
    if learning_session.current_position >= total:
        learning_session.status = "completed"
        learning_session.completed_at = utc_now()
        _record_event(session, learning_session, "learning_session_completed")
        session.commit()
        return SessionReply(f"今晚的 {total} 道题已经完成。辛苦了，明天继续。", learning_session.id)

    learning_session.current_position += 1
    learning_session.answer_revealed = False
    _record_event(session, learning_session, "learning_question_advanced")
    session.commit()
    return SessionReply(_format_question(session, learning_session), learning_session.id)


def end_session(session: Session, user_id: str) -> SessionReply:
    return _finish_session(session, user_id, "ended", "本次学习已结束，进度已经保存。")


def skip_session(session: Session, user_id: str) -> SessionReply:
    return _finish_session(session, user_id, "skipped", "今晚已跳过。明天再继续也没关系。")


def _finish_session(
    session: Session, user_id: str, status: str, reply: str
) -> SessionReply:
    learning_session = _active_session(session, user_id)
    if not learning_session:
        return SessionReply("当前没有进行中的学习。")
    learning_session.status = status
    learning_session.completed_at = utc_now()
    _record_event(session, learning_session, f"learning_session_{status}")
    session.commit()
    return SessionReply(reply, learning_session.id)


def _format_question(session: Session, learning_session: LearningSession) -> str:
    content = session.get(Content, learning_session.content_id)
    question = _current_question(session, learning_session)
    total = _question_count(session, learning_session.content_id)
    if not content or not question:
        return "当前学习内容不完整，请稍后再试。"
    return "\n".join(
        [
            "深度学习",
            f"《{content.title or '未命名内容'}》",
            "",
            f"第 {question.position}/{total} 题",
            question.question,
            "",
            "发送“查看答案”后再继续。",
        ]
    )


def _active_session(session: Session, user_id: str) -> LearningSession | None:
    return session.scalar(
        select(LearningSession)
        .where(LearningSession.user_id == user_id, LearningSession.status == "active")
        .order_by(LearningSession.id.desc())
        .limit(1)
    )


def _current_question(
    session: Session, learning_session: LearningSession
) -> LearningQuestion | None:
    return session.scalar(
        select(LearningQuestion).where(
            LearningQuestion.content_id == learning_session.content_id,
            LearningQuestion.position == learning_session.current_position,
            LearningQuestion.verification_status == "verified",
        )
    )


def _question_count(session: Session, content_id: int) -> int:
    return session.scalar(
        select(func.count(LearningQuestion.id)).where(
            LearningQuestion.content_id == content_id,
            LearningQuestion.verification_status == "verified",
        )
    ) or 0


def _record_event(
    session: Session, learning_session: LearningSession, event_type: str
) -> None:
    metadata = {
        "learning_session_id": learning_session.id,
        "content_id": learning_session.content_id,
        "current_position": learning_session.current_position,
    }
    record_trace(
        session,
        stage="feedback",
        event_type=event_type,
        metadata=metadata,
    )
    record_audit(
        session,
        actor=learning_session.user_id,
        action=event_type,
        entity_type="learning_session",
        entity_id=str(learning_session.id),
        metadata=metadata,
    )
