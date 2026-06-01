import asyncio
from datetime import timedelta

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.jobs.handlers import dispatch_job
from app.jobs.repository import enqueue, mark_failed, recover_stale_jobs
from app.models.base import Base, utc_now
from app.models.job import Job
from app.models.trace import TraceEvent


def test_echo_job_writes_trace() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine, expire_on_commit=False)

    with session_local() as session:
        job = enqueue(session, job_type="echo", payload={"message": "hello"})
        session.flush()
        asyncio.run(dispatch_job(session, job.job_type, job.payload))
        session.commit()

        traces = session.scalars(select(TraceEvent)).all()
        assert len(traces) == 1
        assert traces[0].event_type == "echo_job_completed"


def test_stale_running_job_returns_to_pending() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine, expire_on_commit=False)

    with session_local() as session:
        job = enqueue(session, job_type="echo", payload={"message": "hello"})
        session.flush()
        job.status = "running"
        job.locked_at = utc_now() - timedelta(seconds=121)
        session.commit()

        recovered = recover_stale_jobs(session, lock_timeout_seconds=120)

        assert recovered == 1
        assert job.status == "pending"
        assert job.locked_at is None
        assert "Recovered stale" in str(job.last_error)


def test_failed_job_retries_then_reaches_terminal_failure() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine, expire_on_commit=False)

    with session_local() as session:
        job = enqueue(
            session,
            job_type="echo",
            payload={"message": "hello"},
            max_attempts=2,
        )
        session.flush()
        job.attempt_count = 1

        assert mark_failed(session, job, RuntimeError("first")) == "pending"
        job.attempt_count = 2
        assert mark_failed(session, job, RuntimeError("second")) == "failed"
        assert job.last_error == "second"
