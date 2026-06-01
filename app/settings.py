from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "development"
    database_url: str = "sqlite:///./data/information-digestion-agent.db"
    feishu_enabled: bool = False
    feishu_app_id: str = ""
    feishu_app_secret: str = ""
    feishu_test_chat_id: str = ""
    worker_poll_interval_seconds: float = 2.0
    job_lock_timeout_seconds: float = 120.0
    brain_provider: str = "mock"
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-v4-flash"
    deepseek_timeout_seconds: float = 30.0

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    def ensure_local_directories(self) -> None:
        if self.database_url.startswith("sqlite:///./"):
            database_path = Path(self.database_url.removeprefix("sqlite:///"))
            database_path.parent.mkdir(parents=True, exist_ok=True)

    def validate_feishu(self) -> None:
        if not self.feishu_enabled:
            return
        if not self.feishu_app_id or not self.feishu_app_secret:
            raise ValueError(
                "FEISHU_APP_ID and FEISHU_APP_SECRET are required when FEISHU_ENABLED=true"
            )


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_local_directories()
    settings.validate_feishu()
    return settings
