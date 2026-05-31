import logging
import time

from app.jobs.handlers import dispatch_job
from app.jobs.repository import claim_due_job, mark_completed, mark_failed
from app.models.base import SessionLocal, create_all_tables
from app.services.telemetry import record_trace
from app.settings import get_settings

logger = logging.getLogger(__name__)


def process_one_job() -> bool:
    with SessionLocal() as session:
        job = claim_due_job(session)
        if not job:
            return False
        try:
            dispatch_job(session, job.job_type, job.payload)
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
            mark_failed(session, job, error)
        return True


def run_forever() -> None:
    create_all_tables()
    settings = get_settings()
    logger.info("Worker started")
    while True:
        processed = process_one_job()
        if not processed:
            time.sleep(settings.worker_poll_interval_seconds)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_forever()
