from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.base import utc_now
from app.models.job import Job


def enqueue(
    session: Session,
    *,
    job_type: str,
    payload: dict,
    run_at: datetime | None = None,
    max_attempts: int = 3,
) -> Job:
    job = Job(
        job_type=job_type,
        payload=payload,
        run_at=run_at or utc_now(),
        max_attempts=max_attempts,
    )
    session.add(job)
    return job


def recover_stale_jobs(session: Session, *, lock_timeout_seconds: float) -> int:
    stale_before = utc_now() - timedelta(seconds=lock_timeout_seconds)
    jobs = session.scalars(
        select(Job).where(
            Job.status == "running",
            Job.locked_at.is_not(None),
            Job.locked_at <= stale_before,
        )
    ).all()
    for job in jobs:
        job.status = "pending"
        job.locked_at = None
        job.run_at = utc_now()
        job.last_error = "Recovered stale running Job after worker interruption."
    if jobs:
        session.commit()
    return len(jobs)


def claim_due_job(session: Session) -> Job | None:
    job = session.scalar(
        select(Job)
        .where(Job.status == "pending", Job.run_at <= utc_now())
        .order_by(Job.run_at, Job.id)
        .limit(1)
    )
    if not job:
        return None
    job.status = "running"
    job.locked_at = utc_now()
    job.attempt_count += 1
    session.commit()
    return job


def mark_completed(session: Session, job: Job) -> None:
    job.status = "completed"
    job.completed_at = utc_now()
    job.last_error = None
    session.commit()


def mark_failed(session: Session, job: Job, error: Exception) -> str:
    job.last_error = str(error)
    job.locked_at = None
    job.status = "failed" if job.attempt_count >= job.max_attempts else "pending"
    if job.status == "pending":
        job.run_at = utc_now() + timedelta(seconds=min(2**job.attempt_count, 60))
    session.commit()
    return job.status
