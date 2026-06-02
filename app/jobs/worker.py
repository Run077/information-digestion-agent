import asyncio
import logging
import time

from app.jobs.handlers import dispatch_job
from app.jobs.scheduler import (
    enqueue_due_nightly_learning_jobs,
    enqueue_due_quick_awareness_jobs,
)
from app.jobs.repository import (
    claim_due_job,
    mark_completed,
    mark_failed,
    recover_stale_jobs,
)
from app.models.base import SessionLocal, create_all_tables
from app.services.telemetry import record_audit, record_trace
from app.settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


def process_one_job() -> bool:
    with SessionLocal() as session:
        job = claim_due_job(session)
        if not job:
            return False
        try:
            asyncio.run(dispatch_job(session, job.job_type, job.payload))
            record_trace(
                session,
                stage="lifecycle",
                event_type="job_completed",
                metadata={"job_id": job.id, "job_type": job.job_type},
            )
            session.commit()
            mark_completed(session, job)
        except Exception as error:
            logger.exception("Job %s failed", job.id)
            record_trace(
                session,
                stage="lifecycle",
                event_type="job_failed",
                metadata={"job_id": job.id, "job_type": job.job_type},
                output_summary=str(error),
            )
            session.commit()
            status = mark_failed(session, job, error)
            record_audit(
                session,
                action="job_failed" if status == "failed" else "job_retry_scheduled",
                entity_type="job",
                entity_id=str(job.id),
                reason=str(error),
                metadata={"job_type": job.job_type, "attempt_count": job.attempt_count},
            )
            session.commit()
        return True


def run_forever() -> None:
    create_all_tables()
    logger.info("Worker started")
    while True:
        with SessionLocal() as session:
            enqueue_due_quick_awareness_jobs(session)
            enqueue_due_nightly_learning_jobs(session)
            recovered = recover_stale_jobs(
                session, lock_timeout_seconds=settings.job_lock_timeout_seconds
            )
            if recovered:
                logger.warning("Recovered %s stale Jobs", recovered)
        processed = process_one_job()
        if not processed:
            time.sleep(settings.worker_poll_interval_seconds)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_forever()
