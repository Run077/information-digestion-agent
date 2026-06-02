from datetime import datetime

from sqlalchemy import Boolean, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, utc_now


class UserPreference(Base):
    __tablename__ = "user_preferences"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    reply_mode: Mapped[str] = mapped_column(String(32), default="quiet")
    quick_digest_time: Mapped[str] = mapped_column(String(5), default="08:30")
    nightly_learning_time: Mapped[str] = mapped_column(String(5), default="20:30")
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Shanghai")
    instant_news_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    guided_edit_step: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )
