from datetime import date, datetime

from sqlalchemy import JSON, Date, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, utc_now


class Delivery(Base):
    __tablename__ = "deliveries"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(String(255), index=True)
    content_id: Mapped[int | None] = mapped_column(
        ForeignKey("contents.id"), index=True, nullable=True
    )
    learning_session_id: Mapped[int | None] = mapped_column(
        ForeignKey("learning_sessions.id"), index=True, nullable=True
    )
    delivery_type: Mapped[str] = mapped_column(String(64), index=True)
    delivery_date: Mapped[date] = mapped_column(Date, index=True)
    chat_id: Mapped[str] = mapped_column(String(255), index=True)
    status: Mapped[str] = mapped_column(String(32), default="pending", index=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    payload_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
