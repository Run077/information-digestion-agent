from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.jobs.handlers import dispatch_job
from app.jobs.repository import enqueue
from app.models.base import Base
from app.models.job import Job
from app.models.trace import TraceEvent


def test_echo_job_writes_trace() -> None:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine, expire_on_commit=False)

    with session_local() as session:
        job = enqueue(session, job_type="echo", payload={"message": "hello"})
        session.flush()
        dispatch_job(session, job.job_type, job.payload)
        session.commit()

        traces = session.scalars(select(TraceEvent)).all()
        assert len(traces) == 1
        assert traces[0].event_type == "echo_job_completed"
