from datetime import datetime, timezone

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.settings import get_settings


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


settings = get_settings()
engine_kwargs = {"connect_args": {"check_same_thread": False}} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, **engine_kwargs)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def create_all_tables() -> None:
    from app.models import audit, content, delivery, job, learning, message, trace  # noqa: F401

    Base.metadata.create_all(engine)
    _migrate_local_sqlite()


def _migrate_local_sqlite() -> None:
    if not settings.database_url.startswith("sqlite"):
        return
    columns = {column["name"] for column in inspect(engine).get_columns("contents")}
    additions = {
        "content_type": "VARCHAR(64) NOT NULL DEFAULT ''",
        "value_score": "INTEGER NOT NULL DEFAULT 0",
        "timeliness_score": "INTEGER NOT NULL DEFAULT 0",
        "summary": "TEXT NOT NULL DEFAULT ''",
        "classification_reason": "TEXT NOT NULL DEFAULT ''",
    }
    with engine.begin() as connection:
        for name, definition in additions.items():
            if name not in columns:
                connection.execute(text(f"ALTER TABLE contents ADD COLUMN {name} {definition}"))
