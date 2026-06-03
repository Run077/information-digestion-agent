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
    from app.models import audit, content, delivery, feedback, job, learning, message, preference, profile, trace  # noqa: F401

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
        delivery_columns = {
            column["name"]: column for column in inspect(engine).get_columns("deliveries")
        }
        indexes = inspect(engine).get_unique_constraints("deliveries")
        if (
            any(item["name"] == "uq_delivery_user_type_date" for item in indexes)
            or not delivery_columns["content_id"]["nullable"]
            or not delivery_columns["learning_session_id"]["nullable"]
        ):
            _rebuild_deliveries_table(connection)


def _rebuild_deliveries_table(connection) -> None:
    connection.execute(text("DROP TABLE IF EXISTS deliveries_new"))
    connection.execute(
        text(
            """
            CREATE TABLE deliveries_new (
                id INTEGER NOT NULL PRIMARY KEY,
                user_id VARCHAR(255) NOT NULL,
                content_id INTEGER,
                learning_session_id INTEGER,
                delivery_type VARCHAR(64) NOT NULL,
                delivery_date DATE NOT NULL,
                chat_id VARCHAR(255) NOT NULL,
                status VARCHAR(32) NOT NULL,
                sent_at DATETIME,
                payload_json JSON NOT NULL,
                created_at DATETIME NOT NULL,
                FOREIGN KEY(content_id) REFERENCES contents (id),
                FOREIGN KEY(learning_session_id) REFERENCES learning_sessions (id)
            )
            """
        )
    )
    connection.execute(text("INSERT INTO deliveries_new SELECT * FROM deliveries"))
    connection.execute(text("DROP TABLE deliveries"))
    connection.execute(text("ALTER TABLE deliveries_new RENAME TO deliveries"))
