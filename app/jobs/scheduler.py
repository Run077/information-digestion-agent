from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.jobs.repository import enqueue
from app.models.job import Job
from app.models.message import ChannelMessage
from app.services.telemetry import record_audit, record_trace

SHANGHAI = ZoneInfo("Asia/Shanghai")
NIGHTLY_DELIVERY_TIME = time(hour=20, minute=30)
QUICK_DIGEST_TIME = time(hour=8, minute=30)


def enqueue_due_nightly_learning_jobs(
    session: Session, *, now: datetime | None = None
) -> int:
    local_now = (now or datetime.now(SHANGHAI)).astimezone(SHANGHAI)
    if local_now.time() < NIGHTLY_DELIVERY_TIME:
        return 0
    delivery_date = local_now.date()
    users = _latest_chat_by_user(session)
    created = 0
    for user_id, chat_id in users.items():
        dedupe_key = _job_key(user_id, delivery_date)
        existing = session.scalar(
            select(Job).where(
                Job.job_type == "nightly_learning_delivery",
                Job.payload["dedupe_key"].as_string() == dedupe_key,
            )
        )
        if existing:
            continue
        job = enqueue(
            session,
            job_type="nightly_learning_delivery",
            payload={
                "user_id": user_id,
                "chat_id": chat_id,
                "delivery_date": delivery_date.isoformat(),
                "dedupe_key": dedupe_key,
            },
        )
        session.flush()
        record_trace(
            session,
            stage="lifecycle",
            event_type="nightly_learning_job_enqueued",
            metadata={"job_id": job.id, "user_id": user_id, "delivery_date": str(delivery_date)},
        )
        record_audit(
            session,
            action="nightly_learning_job_enqueued",
            entity_type="job",
            entity_id=str(job.id),
            reason="Daily 20:30 learning delivery scheduled.",
        )
        created += 1
    if created:
        session.commit()
    return created


def enqueue_due_quick_awareness_jobs(
    session: Session, *, now: datetime | None = None
) -> int:
    local_now = (now or datetime.now(SHANGHAI)).astimezone(SHANGHAI)
    if local_now.time() < QUICK_DIGEST_TIME:
        return 0
    delivery_date = local_now.date()
    users = _latest_chat_by_user(session)
    created = 0
    for user_id, chat_id in users.items():
        dedupe_key = f"quick_awareness:{user_id}:{delivery_date.isoformat()}"
        existing = session.scalar(
            select(Job).where(
                Job.job_type == "quick_awareness_digest",
                Job.payload["dedupe_key"].as_string() == dedupe_key,
            )
        )
        if existing:
            continue
        job = enqueue(
            session,
            job_type="quick_awareness_digest",
            payload={
                "user_id": user_id,
                "chat_id": chat_id,
                "delivery_date": delivery_date.isoformat(),
                "dedupe_key": dedupe_key,
            },
        )
        session.flush()
        record_trace(
            session,
            stage="lifecycle",
            event_type="quick_awareness_job_enqueued",
            metadata={"job_id": job.id, "user_id": user_id, "delivery_date": str(delivery_date)},
        )
        record_audit(
            session,
            action="quick_awareness_job_enqueued",
            entity_type="job",
            entity_id=str(job.id),
            reason="Daily 08:30 Quick Awareness digest scheduled.",
        )
        created += 1
    if created:
        session.commit()
    return created


def _latest_chat_by_user(session: Session) -> dict[str, str]:
    messages = session.scalars(
        select(ChannelMessage)
        .where(ChannelMessage.sender_id != "")
        .order_by(ChannelMessage.id.desc())
    ).all()
    users = {}
    for message in messages:
        users.setdefault(message.sender_id, message.chat_id)
    return users


def _job_key(user_id: str, delivery_date: date) -> str:
    return f"nightly_learning:{user_id}:{delivery_date.isoformat()}"
