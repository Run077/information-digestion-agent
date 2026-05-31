from app.jobs.repository import enqueue
from app.models.base import SessionLocal, create_all_tables


def main() -> None:
    create_all_tables()
    with SessionLocal() as session:
        job = enqueue(session, job_type="echo", payload={"message": "hello harness"})
        session.commit()
        print(f"enqueued job {job.id}")


if __name__ == "__main__":
    main()
